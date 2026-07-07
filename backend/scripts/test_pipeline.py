import os
import sys
import json
import time

# Ensure backend directory is in the path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

from pipeline.track_players import track_players
from pipeline.court_calibration import CourtCalibration
from pipeline.hit_detection import detect_hits
from pipeline.build_rally_data import build_rally_data
from pipeline.stats import compute_stats
from pipeline.router import route_rally

def main():
    if len(sys.argv) < 2:
        # Default to demo_rally_1.mp4 in clips folder if it exists
        video_path = os.path.join(BASE_DIR, "clips", "demo_rally_1.mp4")
        if not os.path.exists(video_path):
            # Try sample_raw.mp4 in root
            video_path = os.path.join(os.path.dirname(BASE_DIR), "sample_raw.mp4")
            if not os.path.exists(video_path):
                print("Usage: python test_pipeline.py <video_path>")
                print("Or place sample_raw.mp4 in the workspace root folder.")
                sys.exit(1)
    else:
        video_path = sys.argv[1]

    print("=" * 60)
    print("STARTING BADMINTON RALLY ANALYSIS COACH INTEGRATION TEST")
    print(f"Video file: {video_path}")
    print("=" * 60)

    # 1. Court Calibration corners (elevated court standard layout)
    # Mapping coordinates
    corners = [[235, 130], [405, 130], [75, 340], [565, 340]]
    print(f"\n[1/6] Initializing Court Calibration...")
    print(f"Pixel corners: {corners}")
    cal = CourtCalibration(corners)
    print("Homography matrices built successfully.")
    
    # Test a few pixel conversions
    p_center = cal.pixel_to_court(640, 480)
    p_baseline_bot = cal.pixel_to_court(640, 680)
    p_baseline_top = cal.pixel_to_court(640, 260)
    print(f"  Center Frame Pixel (640, 480) -> Court Coordinate: {p_center}m")
    print(f"  Bottom Baseline Pixel (640, 680) -> Court Coordinate: {p_baseline_bot}m (Expected: y=0m)")
    print(f"  Top Baseline Pixel (640, 260) -> Court Coordinate: {p_baseline_top}m (Expected: y=13.4m)")

    # 2. Player Tracking
    print(f"\n[2/6] Running Player Tracking (YOLOv8 + ByteTrack)...")
    t0 = time.time()
    tracking_res = track_players(video_path)
    t_track = time.time() - t0
    print(f"Tracking complete in {t_track:.2f}s.")
    print(f"Total video frames: {tracking_res['frame_count']}")
    print(f"FPS: {tracking_res['fps']:.2f}")
    print(f"Player Top trajectory count: {len(tracking_res['trajectories']['player_top'])} points")
    print(f"Player Bottom trajectory count: {len(tracking_res['trajectories']['player_bottom'])} points")

    # 3. Hit Detection
    print(f"\n[3/6] Running Hit Detection (Audio-Visual)...")
    t0 = time.time()
    hits = detect_hits(video_path, tracking_res["trajectories"], cal)
    t_hits = time.time() - t0
    print(f"Hit detection complete in {t_hits:.2f}s.")
    print(f"Detected {len(hits)} hits:")
    for h in hits:
        print(f"  - Time: {h['timestamp']}s | Player: {h['player_id']} | Court position: ({h['court_x']:.2f}m, {h['court_y']:.2f}m)")

    # 4. Structured Rally Data
    print(f"\n[4/6] Building Structured Rally Data...")
    rally_id = "test_rally_123"
    rally_data = build_rally_data(rally_id, video_path, tracking_res, cal, hits)
    print(f"Duration: {rally_data['metadata']['duration']}s")
    print("Schema assembled successfully.")

    # 5. Stats Computation
    print(f"\n[5/6] Computing Statistical Insights...")
    stats = compute_stats(rally_data)
    print("Player Bottom Stats:")
    print(f"  - Distance: {stats['players']['player_bottom']['distance_covered_meters']}m")
    print(f"  - Avg Speed: {stats['players']['player_bottom']['average_speed_m_s']}m/s")
    print(f"  - Forecourt/Rearcourt: {stats['players']['player_bottom']['forecourt_occupancy_pct']}% / {stats['players']['player_bottom']['rearcourt_occupancy_pct']}%")
    print(f"  - Left/Right bias: {stats['players']['player_bottom']['left_side_bias_pct']}% / {stats['players']['player_bottom']['right_side_bias_pct']}%")
    print("Player Top Stats:")
    print(f"  - Distance: {stats['players']['player_top']['distance_covered_meters']}m")
    print(f"  - Avg Speed: {stats['players']['player_top']['average_speed_m_s']}m/s")
    print(f"  - Forecourt/Rearcourt: {stats['players']['player_top']['forecourt_occupancy_pct']}% / {stats['players']['player_top']['rearcourt_occupancy_pct']}%")
    print(f"  - Left/Right bias: {stats['players']['player_top']['left_side_bias_pct']}% / {stats['players']['player_top']['right_side_bias_pct']}%")

    # 6. Routing Decision
    print(f"\n[6/6] Executing Local vs AI Routing...")
    decision = route_rally(stats)
    print(f"Complexity Score: {decision['complexity_score']}/10")
    print(f"Routed To: {decision['routed_to'].upper()}")
    if decision["routed_to"] == "local":
        print("\n=== LOCAL COACHING REPORT ===")
        print(decision["coaching_feedback"])
    else:
        print("\nComplexity score is above threshold (>=4.0). Escalated to Gemma.")
        print("Set up Fireworks API key to retrieve LLM report via gemma_client.")

    print("\n" + "=" * 60)
    print("PIPELINE TEST COMPLETED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    main()
