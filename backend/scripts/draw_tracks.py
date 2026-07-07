import os
import cv2
from ultralytics import YOLO

def draw_tracks():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    video_path = os.path.join(os.path.dirname(script_dir), "clips", "demo_rally_1.mp4")
    output_path = os.path.join(os.path.dirname(script_dir), "clips", "demo_rally_1_debug.mp4")
    
    if not os.path.exists(video_path):
        print(f"Error: Video not found at {video_path}")
        return

    print("Running tracking and drawing debug boxes...")
    model = YOLO("yolov8n.pt")
    
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (w, h))
    
    results = model.track(source=video_path, persist=True, verbose=False)
    
    cap_read = cv2.VideoCapture(video_path)
    
    for frame_idx, result in enumerate(results):
        ret, frame = cap_read.read()
        if not ret:
            break
            
        if result.boxes is not None and result.boxes.id is not None:
            boxes = result.boxes.xyxy.cpu().numpy()
            ids = result.boxes.id.cpu().numpy().astype(int)
            cls = result.boxes.cls.cpu().numpy().astype(int)
            
            for bbox, track_id, class_id in zip(boxes, ids, cls):
                if class_id == 0: # person
                    x1, y1, x2, y2 = map(int, bbox)
                    # Draw box
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    # Draw label
                    cv2.putText(frame, f"ID: {track_id}", (x1, y1 - 5),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                                
        out.write(frame)
        
    cap_read.release()
    out.release()
    print(f"Debug video saved to: {output_path}")

if __name__ == "__main__":
    draw_tracks()
