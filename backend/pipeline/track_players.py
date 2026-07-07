import os
import cv2
import numpy as np
from ultralytics import YOLO

def track_players(video_path, model_name="yolov8n.pt"):
    """
    Tracks players in a badminton rally video using YOLOv8 and ByteTrack.
    Identifies the top two tracks (for singles play) and classifies them
    as 'player_top' and 'player_bottom'. Interpolates missing frames.
    
    Returns:
        dict: {
            "fps": float,
            "width": int,
            "height": int,
            "frame_count": int,
            "trajectories": {
                "player_top": [{"frame": int, "timestamp": float, "bbox": [x1, y1, x2, y2], "center": [cx, cy]}, ...],
                "player_bottom": [{"frame": int, "timestamp": float, "bbox": [x1, y1, x2, y2], "center": [cx, cy]}, ...]
            }
        }
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video not found at: {video_path}")

    # Initialize video capture to get metadata
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()

    if fps == 0 or frame_count == 0:
        raise ValueError(f"Could not read video metadata from {video_path}")

    print(f"Tracking players in {video_path}...")
    print(f"Metadata - Resolution: {width}x{height}, FPS: {fps:.2f}, Frames: {frame_count}")

    # Load YOLOv8 model (downloads automatically if not present)
    model = YOLO(model_name)

    # Dictionary to collect raw tracking results: track_id -> {frame: (bbox, center)}
    raw_tracks = {}

    # Run tracking on the video
    # persist=True ensures track IDs are maintained across frames
    results = model.track(source=video_path, tracker="bytetrack.yaml", persist=True, verbose=False)

    for frame_idx, result in enumerate(results):
        if result.boxes is None or result.boxes.id is None:
            continue
        
        boxes = result.boxes.xyxy.cpu().numpy()
        ids = result.boxes.id.cpu().numpy().astype(int)
        cls = result.boxes.cls.cpu().numpy().astype(int)

        for bbox, track_id, class_id in zip(boxes, ids, cls):
            # Class 0 is 'person' in COCO dataset
            if class_id == 0:
                x1, y1, x2, y2 = bbox
                cx = (x1 + x2) / 2.0
                cy = (y1 + y2) / 2.0
                
                if track_id not in raw_tracks:
                    raw_tracks[track_id] = {}
                raw_tracks[track_id][frame_idx] = (bbox.tolist(), [cx, cy])

    if len(raw_tracks) < 2:
        print(f"Warning: YOLO tracked fewer than 2 people (found {len(raw_tracks)} tracks).")
        # If we didn't find enough, we will create dummy tracks or fallback
        if len(raw_tracks) == 0:
            raw_tracks[1] = {i: ([0, 0, 10, 10], [5, 5]) for i in range(frame_count)}
            raw_tracks[2] = {i: ([0, 0, 10, 10], [5, 5]) for i in range(frame_count)}
        elif len(raw_tracks) == 1:
            only_id = list(raw_tracks.keys())[0]
            other_id = only_id + 1
            raw_tracks[other_id] = {i: ([0, 0, 10, 10], [5, 5]) for i in range(frame_count)}

    # Select the two track IDs with the most detections
    sorted_tracks = sorted(raw_tracks.items(), key=lambda item: len(item[1]), reverse=True)
    track1_id, track1_data = sorted_tracks[0]
    track2_id, track2_data = sorted_tracks[1]

    # Classify as top or bottom based on average y-coordinate
    avg_y1 = np.mean([data[1][1] for data in track1_data.values()])
    avg_y2 = np.mean([data[1][1] for data in track2_data.values()])

    if avg_y1 < avg_y2:
        top_track_id, top_data = track1_id, track1_data
        bottom_track_id, bottom_data = track2_id, track2_data
    else:
        top_track_id, top_data = track2_id, track2_data
        bottom_track_id, bottom_data = track1_id, track1_data

    print(f"Assigned Player Top (Track ID: {top_track_id}), Player Bottom (Track ID: {bottom_track_id})")

    # Helper function to interpolate missing frames for a track
    def interpolate_track(track_data):
        interpolated = []
        # Find first and last frames with data
        frames_present = sorted(track_data.keys())
        first_frame = frames_present[0]
        last_frame = frames_present[-1]

        # For frames before the first detection, copy the first detection
        for f in range(0, first_frame):
            bbox, center = track_data[first_frame]
            timestamp = f / fps
            interpolated.append({
                "frame": f,
                "timestamp": round(timestamp, 3),
                "bbox": bbox,
                "center": center
            })

        # For frames in between, interpolate
        for f in range(first_frame, last_frame + 1):
            timestamp = f / fps
            if f in track_data:
                bbox, center = track_data[f]
            else:
                # Find previous frame and next frame with data
                prev_f = max([pf for pf in frames_present if pf < f])
                next_f = min([nf for nf in frames_present if nf > f])
                
                prev_bbox, prev_center = track_data[prev_f]
                next_bbox, next_center = track_data[next_f]
                
                # Compute interpolation factor
                factor = (f - prev_f) / (next_f - prev_f)
                
                # Interpolate bbox
                bbox = (np.array(prev_bbox) + factor * (np.array(next_bbox) - np.array(prev_bbox))).tolist()
                # Interpolate center
                center = (np.array(prev_center) + factor * (np.array(next_center) - np.array(prev_center))).tolist()
            
            interpolated.append({
                "frame": f,
                "timestamp": round(timestamp, 3),
                "bbox": bbox,
                "center": center
            })

        # For frames after the last detection, copy the last detection
        for f in range(last_frame + 1, frame_count):
            bbox, center = track_data[last_frame]
            timestamp = f / fps
            interpolated.append({
                "frame": f,
                "timestamp": round(timestamp, 3),
                "bbox": bbox,
                "center": center
            })

        return interpolated

    interpolated_top = interpolate_track(top_data)
    interpolated_bottom = interpolate_track(bottom_data)

    return {
        "fps": fps,
        "width": width,
        "height": height,
        "frame_count": frame_count,
        "trajectories": {
            "player_top": interpolated_top,
            "player_bottom": interpolated_bottom
        }
    }

if __name__ == "__main__":
    # Test script if executed directly
    import sys
    if len(sys.argv) < 2:
        print("Usage: python track_players.py <video_path>")
        sys.exit(1)
        
    try:
        results = track_players(sys.argv[1])
        print("Success!")
        print(f"Top trajectory frames: {len(results['trajectories']['player_top'])}")
        print(f"Bottom trajectory frames: {len(results['trajectories']['player_bottom'])}")
    except Exception as e:
        print(f"Error: {e}")
