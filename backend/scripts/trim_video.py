import os
import sys

def trim_video():
    # Adjust paths based on where this script is run
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    input_path = os.path.join(os.path.dirname(base_dir), "sample_raw.mp4")
    output_dir = os.path.join(base_dir, "clips")
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "demo_rally_1.mp4")

    if not os.path.exists(input_path):
        print(f"Error: Input video not found at {input_path}")
        sys.exit(1)

    print(f"Loading moviepy to trim {input_path}...")
    from moviepy import VideoFileClip

    with VideoFileClip(input_path) as clip:
        original_duration = clip.duration
        print(f"Original video duration: {original_duration:.2f}s")
        
        # We target a 15-second rally. If the video is shorter, we take the whole thing.
        start_time = 0.0
        # If the video is long, let's trim a segment that is active.
        # Often the start has intros, so let's start at 5s if available.
        if original_duration > 25.0:
            start_time = 5.0
            end_time = min(start_time + 15.0, original_duration)
        else:
            start_time = 0.0
            end_time = original_duration

        print(f"Trimming subclip from {start_time:.2f}s to {end_time:.2f}s...")
        subclip = clip.subclipped(start_time, end_time)
        
        # Write output file
        subclip.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            temp_audiofile="temp-audio.m4a",
            remove_temp=True
        )
        print(f"Trimmed video saved successfully to: {output_path}")

if __name__ == "__main__":
    trim_video()
