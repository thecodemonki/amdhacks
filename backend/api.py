import os
import uuid
import json
import time
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Import pipeline modules
from pipeline.track_players import track_players
from pipeline.court_calibration import CourtCalibration
from pipeline.hit_detection import detect_hits
from pipeline.build_rally_data import build_rally_data
from pipeline.stats import compute_stats
from pipeline.router import route_rally, update_routing_log_metrics
from gemma_client import generate_coaching_feedback

# Initialize paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CLIPS_DIR = os.path.join(BASE_DIR, "clips")
HISTORY_FILE = os.path.join(BASE_DIR, "router_history.json")
os.makedirs(CLIPS_DIR, exist_ok=True)

app = FastAPI(title="Badminton Rally Analysis Coach API")

# Configure CORS so React app can make requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Allow all origins in development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Expose clips directory so the frontend can stream MP4s directly
app.mount("/clips", StaticFiles(directory=CLIPS_DIR), name="clips")

# Static configuration for our preloaded demo clips
DEMO_CLIPS = [
    {
        "id": "demo_rally_1",
        "filename": "demo_rally_1.mp4",
        "label": "Singles Rally - Professional Match (Nice Angle)",
        # Standard elevated perspective pixel corners
        # Top-Left, Top-Right, Bottom-Left, Bottom-Right
        "calibration": [[235, 130], [405, 130], [75, 340], [565, 340]] 
    }
]

# Write default calibration file if not existing
def init_demo_calibrations():
    for clip in DEMO_CLIPS:
        cal_path = os.path.join(CLIPS_DIR, f"{clip['id']}_calibration.json")
        if not os.path.exists(cal_path):
            with open(cal_path, "w") as f:
                json.dump(clip["calibration"], f)

init_demo_calibrations()

@app.get("/api/demo-clips")
def get_demo_clips():
    """
    Returns the list of pre-configured demo clips.
    """
    return DEMO_CLIPS

@app.post("/api/analyze")
async def analyze_rally(
    file: UploadFile = File(None),
    demo_id: str = Form(None),
    calibration_points: str = Form(None) # JSON string of [[x,y], [x,y], [x,y], [x,y]]
):
    """
    Executes the entire Badminton Rally Analysis Pipeline.
    Accepts either an uploaded file or a preloaded demo clip ID, 
    processes it through player tracking, court calibration, hit detection, 
    statistics generation, and routing/AI coaching.
    """
    rally_id = f"rally_{uuid.uuid4().hex[:8]}"
    video_path = None
    temp_file = False
    
    # 1. Determine video source
    if file:
        # Save uploaded file
        temp_filename = f"upload_{rally_id}.mp4"
        video_path = os.path.join(CLIPS_DIR, temp_filename)
        with open(video_path, "wb") as f:
            content = await file.read()
            f.write(content)
        temp_file = True
    elif demo_id:
        demo = next((c for c in DEMO_CLIPS if c["id"] == demo_id), None)
        if not demo:
            raise HTTPException(status_code=400, detail=f"Demo clip ID '{demo_id}' not found.")
        video_path = os.path.join(CLIPS_DIR, demo["filename"])
        if not os.path.exists(video_path):
            raise HTTPException(status_code=404, detail=f"Demo video file '{demo['filename']}' not found in clips directory.")
    else:
        raise HTTPException(status_code=400, detail="Must provide either an uploaded file or a demo_id.")

    try:
        # 2. Determine calibration corners
        corners = None
        if calibration_points:
            try:
                corners = json.loads(calibration_points)
                if len(corners) != 4:
                    raise ValueError
            except Exception:
                raise HTTPException(status_code=400, detail="calibration_points must be a JSON array of 4 coordinate pairs [[x,y], ...].")
        else:
            # Look for preloaded calibration JSON matching the video name
            video_basename = os.path.splitext(os.path.basename(video_path))[0]
            cal_file = os.path.join(CLIPS_DIR, f"{video_basename}_calibration.json")
            if os.path.exists(cal_file):
                with open(cal_file, "r") as f:
                    corners = json.load(f)
            else:
                # Default fallback corners for a 1280x720 frame
                corners = [[470, 260], [810, 260], [150, 680], [1130, 680]]

        # 3. Instantiate Court Calibration
        calibration = CourtCalibration(corners)

        # 4. Step 1: Player Tracking (YOLOv8 + ByteTrack)
        t_start = time.time()
        tracking_results = track_players(video_path)

        # 5. Step 3: Hit Detection (Audio transient + Video motion alignment)
        hits = detect_hits(video_path, tracking_results["trajectories"], calibration)

        # 6. Step 4: Structured Rally Data
        rally_data = build_rally_data(
            rally_id=rally_id,
            video_path=video_path,
            tracking_results=tracking_results,
            calibration=calibration,
            hits=hits
        )

        # 7. Step 5: Stats Computation
        stats = compute_stats(rally_data)

        # 8. Step 6: Route Decision (Local template vs Gemma AI Escalation)
        routing_decision = route_rally(stats, history_file=HISTORY_FILE)

        coaching_text = routing_decision["coaching_feedback"]
        tokens_used = 0
        latency_ms = 0

        # 9. Step 7: Gemma Escalation if required
        if routing_decision["routed_to"] == "gemma":
            t_gemma_start = time.time()
            gemma_payload = generate_coaching_feedback(stats, hits)
            t_gemma_delta = int((time.time() - t_gemma_start) * 1000)
            
            coaching_text = gemma_payload["feedback"]
            tokens_used = gemma_payload["tokens_used"]
            latency_ms = gemma_payload["latency_ms"]
            
            # Update history log with actual API metrics
            update_routing_log_metrics(
                rally_id=rally_id,
                tokens_used=tokens_used,
                latency_ms=latency_ms,
                history_file=HISTORY_FILE
            )

        # Prepare final API payload
        response_payload = {
            "rally_id": rally_id,
            "video_url": f"/clips/{os.path.basename(video_path)}",
            "metadata": rally_data["metadata"],
            "trajectories": rally_data["player_trajectories"],
            "hits": rally_data["hits"],
            "stats": stats,
            "routing": {
                "complexity_score": routing_decision["complexity_score"],
                "routed_to": routing_decision["routed_to"],
                "coaching_feedback": coaching_text,
                "tokens_used": tokens_used,
                "latency_ms": latency_ms
            }
        }
        
        return response_payload

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Pipeline error: {str(e)}")
        
    finally:
        # Clean up temp file only if we failed (to keep successes visible in clips folder for display)
        # In a production system, we'd clean up regularly or use a separate static store.
        pass

@app.get("/api/dashboard-history")
def get_dashboard_history():
    """
    Returns the log history of routing decisions, token usage, and latencies.
    """
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return []
    return []

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
