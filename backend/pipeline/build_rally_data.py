import os
import json

def build_rally_data(rally_id, video_path, tracking_results, calibration, hits, output_dir=None):
    """
    Combines player tracking trajectories, court calibration, and hit detection
    into a unified structured rally dataset and optionally saves it as JSON.
    
    Args:
        rally_id (str): Unique identifier for this rally.
        video_path (str): Path to input video file.
        tracking_results (dict): Output from track_players containingTrajectories.
        calibration (CourtCalibration): Calibrated CourtCalibration instance.
        hits (list): Output from detect_hits.
        output_dir (str, optional): Directory to save the JSON output file.
        
    Returns:
        dict: The structured rally data.
    """
    fps = tracking_results["fps"]
    width = tracking_results["width"]
    height = tracking_results["height"]
    frame_count = tracking_results["frame_count"]
    duration = round(frame_count / fps, 2) if fps > 0 else 0.0

    print(f"Assembling structured rally data for rally_id: {rally_id}...")

    # Map trajectories from pixel coordinates to court coordinates
    mapped_trajectories = {}
    for player_id, frames in tracking_results["trajectories"].items():
        mapped_frames = []
        for f_data in frames:
            px, py = f_data["center"]
            cx, cy = calibration.pixel_to_court(px, py)
            
            mapped_frames.append({
                "frame": f_data["frame"],
                "timestamp": f_data["timestamp"],
                "pixel_x": int(round(px)),
                "pixel_y": int(round(py)),
                "bbox": [round(val, 1) for val in f_data["bbox"]],
                "court_x": cx,
                "court_y": cy
            })
        mapped_trajectories[player_id] = mapped_frames

    # Clean up hit structures to ensure types are JSON serializable
    serializable_hits = []
    for hit in hits:
        serializable_hits.append({
            "timestamp": hit["timestamp"],
            "player_id": hit["player_id"],
            "court_x": hit["court_x"],
            "court_y": hit["court_y"],
            "pixel_x": hit["pixel_x"],
            "pixel_y": hit["pixel_y"]
        })

    # Assemble complete rally payload
    rally_data = {
        "rally_id": rally_id,
        "video_path": video_path,
        "metadata": {
            "fps": fps,
            "width": width,
            "height": height,
            "frame_count": frame_count,
            "duration": duration
        },
        "hits": serializable_hits,
        "player_trajectories": mapped_trajectories
    }

    # Save to file if output_dir is specified
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        file_path = os.path.join(output_dir, f"{rally_id}_rally_data.json")
        with open(file_path, "w") as f:
            json.dump(rally_data, f, indent=2)
        print(f"Structured rally data saved to: {file_path}")

    return rally_data
