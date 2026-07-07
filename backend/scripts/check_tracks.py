import os
from ultralytics import YOLO

def check_detections():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    video_path = os.path.join(os.path.dirname(script_dir), "clips", "demo_rally_1.mp4")
    
    if not os.path.exists(video_path):
        print(f"Error: Video not found at {video_path}")
        return

    model = YOLO("yolov8n.pt")
    results = model.track(source=video_path, persist=True, verbose=False)
    
    track_counts = {}
    track_positions = {}
    
    for frame_idx, result in enumerate(results):
        if result.boxes is None or result.boxes.id is None:
            continue
            
        boxes = result.boxes.xyxy.cpu().numpy()
        ids = result.boxes.id.cpu().numpy().astype(int)
        cls = result.boxes.cls.cpu().numpy().astype(int)
        
        for bbox, track_id, class_id in zip(boxes, ids, cls):
            if class_id == 0: # person
                track_counts[track_id] = track_counts.get(track_id, 0) + 1
                if track_id not in track_positions:
                    track_positions[track_id] = []
                x1, y1, x2, y2 = bbox
                track_positions[track_id].append((frame_idx, (x1+x2)/2, (y1+y2)/2))
                
    print("Unique Tracks and detection counts:")
    for tid, count in sorted(track_counts.items(), key=lambda x: x[1], reverse=True):
        pos_list = track_positions[tid]
        avg_x = sum([p[1] for p in pos_list]) / len(pos_list)
        avg_y = sum([p[2] for p in pos_list]) / len(pos_list)
        print(f"Track ID {tid}: {count} frames, Avg Position: ({avg_x:.1f}, {avg_y:.1f})")

if __name__ == "__main__":
    check_detections()
