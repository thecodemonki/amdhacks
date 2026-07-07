import os
import cv2
import numpy as np
import tempfile
from scipy.signal import find_peaks

def detect_hits(video_path, trajectories, court_calibration, audio_onset_threshold=0.3, motion_threshold=1.5):
    """
    Detects racquet-shuttlecock hit events by cross-referencing audio transients 
    (onset peaks) with visual motion spikes near player positions.
    
    Args:
        video_path (str): Path to input video file.
        trajectories (dict): Player trajectories from track_players.
        court_calibration (CourtCalibration): Calibration object.
        audio_onset_threshold (float): Sensitivity of audio peak detection.
        motion_threshold (float): Minimum frame difference intensity to count as motion.
        
    Returns:
        list: Selected hits, each formatted as:
              {"timestamp": float, "player_id": str, "court_x": float, "court_y": float, "pixel_x": int, "pixel_y": int}
    """
    import moviepy as mpy
    import librosa

    # 1. Extract audio to a temporary WAV file
    print("Extracting audio from video...")
    temp_wav_dir = tempfile.gettempdir()
    wav_path = os.path.join(temp_wav_dir, "temp_badminton_audio.wav")
    
    has_audio = False
    try:
        video_clip = mpy.VideoFileClip(video_path)
        if video_clip.audio is not None:
            # Write audio track to wav
            video_clip.audio.write_audiofile(wav_path, fps=22050, nbytes=2, codec='pcm_s16le', logger=None)
            has_audio = True
            print("Audio extracted successfully.")
        else:
            print("No audio track found in video. Falling back to motion-only hit detection.")
        video_clip.close()
    except Exception as e:
        print(f"Audio extraction failed: {e}. Falling back to motion-only hit detection.")

    # Get video properties
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    if fps == 0:
        cap.release()
        raise ValueError("Could not read FPS from video.")

    # 2. Get candidate hit timestamps from audio (if available)
    candidate_timestamps = []
    if has_audio and os.path.exists(wav_path):
        try:
            # Load audio using librosa
            y, sr = librosa.load(wav_path, sr=22050)
            # Compute onset strength envelope
            onset_env = librosa.onset.onset_strength(y=y, sr=sr)
            # Find onset peaks
            # wait is in frames (~23ms per frame at 22050 sr and default hop_length=512)
            # We want at least 250ms spacing between hits
            hop_length = 512
            wait_frames = int(0.25 * sr / hop_length) 
            
            # Use scipy to find peaks on onset envelope
            peaks, properties = find_peaks(onset_env, prominence=audio_onset_threshold, distance=wait_frames)
            candidate_timestamps = librosa.frames_to_time(peaks, sr=sr, hop_length=hop_length).tolist()
            print(f"Detected {len(candidate_timestamps)} candidate hits from audio: {np.round(candidate_timestamps, 2)}")
            
            # Clean up audio file
            os.remove(wav_path)
        except Exception as e:
            print(f"Librosa onset detection failed: {e}. Falling back to motion-only.")
            has_audio = False

    # 3. Read video frames and compute motion matrices
    print("Analyzing frame differences for motion spikes...")
    
    # Store motion scores per frame for both players
    # motion_scores[frame_idx] = {"player_top": float, "player_bottom": float}
    motion_scores = [None] * frame_count
    
    prev_frame_gray = None
    frame_idx = 0
    
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
            
        frame_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        if prev_frame_gray is not None:
            # Compute pixel-level absolute difference
            diff = cv2.absdiff(frame_gray, prev_frame_gray)
            
            motion_scores[frame_idx] = {}
            for player_id in ["player_top", "player_bottom"]:
                player_frames = trajectories[player_id]
                
                # Check if we have tracking data for this frame
                frame_data = next((item for item in player_frames if item["frame"] == frame_idx), None)
                if frame_data:
                    bbox = frame_data["bbox"]
                    x1, y1, x2, y2 = map(int, bbox)
                    
                    # Ensure bbox is within frame boundaries
                    x1 = max(0, min(width - 1, x1))
                    y1 = max(0, min(height - 1, y1))
                    x2 = max(0, min(width - 1, x2))
                    y2 = max(0, min(height - 1, y2))
                    
                    # Compute mean motion in the player's bounding box region
                    if (x2 - x1) > 0 and (y2 - y1) > 0:
                        roi_diff = diff[y1:y2, x1:x2]
                        mean_diff = np.mean(roi_diff)
                        motion_scores[frame_idx][player_id] = float(mean_diff)
                    else:
                        motion_scores[frame_idx][player_id] = 0.0
                else:
                    motion_scores[frame_idx][player_id] = 0.0
        else:
            # First frame has no prev_frame to compare
            motion_scores[frame_idx] = {"player_top": 0.0, "player_bottom": 0.0}
            
        prev_frame_gray = frame_gray
        frame_idx += 1

    cap.release()

    hits = []
    
    # Define search window for aligning audio peak with motion frame (e.g. +/- 200ms)
    window_sec = 0.20
    window_frames = int(window_sec * fps)

    if has_audio and len(candidate_timestamps) > 0:
        # Cross-reference audio peaks with motion spikes
        for ts in candidate_timestamps:
            target_frame = int(round(ts * fps))
            
            start_frame = max(0, target_frame - window_frames)
            end_frame = min(frame_count - 1, target_frame + window_frames)
            
            best_player = None
            best_frame_idx = target_frame
            max_motion = -1.0
            
            # Find the player and frame with the highest motion spike in this window
            for f in range(start_frame, end_frame + 1):
                scores = motion_scores[f]
                if scores:
                    for p_id in ["player_top", "player_bottom"]:
                        if scores[p_id] > max_motion:
                            max_motion = scores[p_id]
                            best_player = p_id
                            best_frame_idx = f
            
            # Check if the highest motion exceeds the minimum motion threshold
            if max_motion >= motion_threshold:
                # Retrieve player coordinate at that frame
                p_frames = trajectories[best_player]
                frame_data = next((item for item in p_frames if item["frame"] == best_frame_idx), None)
                if frame_data:
                    cx_px, cy_px = frame_data["center"]
                    cx_court, cy_court = court_calibration.pixel_to_court(cx_px, cy_px)
                    
                    hit_ts = best_frame_idx / fps
                    # Avoid adding multiple hits extremely close together
                    if len(hits) == 0 or (hit_ts - hits[-1]["timestamp"]) > 0.35:
                        hits.append({
                            "timestamp": round(float(hit_ts), 2),
                            "player_id": best_player,
                            "court_x": cx_court,
                            "court_y": cy_court,
                            "pixel_x": int(cx_px),
                            "pixel_y": int(cy_px)
                        })
    else:
        # Heuristic/Fallback: Motion-only hit detection
        # Sum motion of both players and find local peaks
        combined_motion = []
        for scores in motion_scores:
            if scores:
                combined_motion.append(scores["player_top"] + scores["player_bottom"])
            else:
                combined_motion.append(0.0)
                
        # Find peaks in combined motion
        # minimum distance between hits: ~0.4s
        min_dist = int(0.4 * fps)
        peaks, _ = find_peaks(combined_motion, height=motion_threshold * 1.5, distance=min_dist)
        
        for pk in peaks:
            # Attribute to whichever player had more motion in that frame
            scores = motion_scores[pk]
            if scores["player_top"] > scores["player_bottom"]:
                best_player = "player_top"
            else:
                best_player = "player_bottom"
                
            p_frames = trajectories[best_player]
            frame_data = next((item for item in p_frames if item["frame"] == pk), None)
            if frame_data:
                cx_px, cy_px = frame_data["center"]
                cx_court, cy_court = court_calibration.pixel_to_court(cx_px, cy_px)
                hits.append({
                    "timestamp": round(float(pk / fps), 2),
                    "player_id": best_player,
                    "court_x": cx_court,
                    "court_y": cy_court,
                    "pixel_x": int(cx_px),
                    "pixel_y": int(cy_px)
                })
                
    print(f"Confirmed {len(hits)} hits: {hits}")
    return hits
