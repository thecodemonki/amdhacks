import numpy as np

def compute_stats(rally_data):
    """
    Computes statistical analysis and heatmap grids from structured rally data.
    
    Args:
        rally_data (dict): The output from build_rally_data.
        
    Returns:
        dict: Statistical analysis payload.
    """
    duration = rally_data["metadata"]["duration"]
    hits = rally_data["hits"]
    trajectories = rally_data["player_trajectories"]

    # Heatmap Grid settings: 12 bins wide (6.1m), 26 bins long (13.4m)
    # Bins map to approximately 0.5m x 0.5m squares
    x_bins = 12
    y_bins = 26
    x_edges = np.linspace(0.0, 6.1, x_bins + 1)
    y_edges = np.linspace(0.0, 13.4, y_bins + 1)

    stats = {
        "rally_id": rally_data["rally_id"],
        "rally_length_seconds": duration,
        "total_hits": len(hits),
        "hit_frequency_per_sec": round(len(hits) / duration, 2) if duration > 0 else 0.0,
        "players": {}
    }

    for player_id in ["player_top", "player_bottom"]:
        traj = trajectories[player_id]
        if not traj:
            continue

        # Extract coordinates
        x_coords = np.array([f["court_x"] for f in traj])
        y_coords = np.array([f["court_y"] for f in traj])

        # Compute 2D histogram for heatmap
        heatmap_counts, _, _ = np.histogram2d(x_coords, y_coords, bins=[x_edges, y_edges])
        # Convert to list of lists for easy JSON serialization
        heatmap_list = heatmap_counts.T.astype(int).tolist() # Transpose so rows are Y, cols are X

        # Compute average positions
        avg_x = np.mean(x_coords)
        avg_y = np.mean(y_coords)

        # Compute variance (spread) for complexity scoring
        var_x = np.var(x_coords)
        var_y = np.var(y_coords)

        # Compute distance and speed
        distances = []
        for i in range(1, len(traj)):
            dx = traj[i]["court_x"] - traj[i-1]["court_x"]
            dy = traj[i]["court_y"] - traj[i-1]["court_y"]
            distances.append(np.sqrt(dx**2 + dy**2))
            
        total_dist = float(np.sum(distances))
        avg_speed = total_dist / duration if duration > 0 else 0.0

        # Occupancy zones
        # player_bottom half: y in [0, 6.7]
        # player_top half: y in [6.7, 13.4]
        # Forecourt boundaries:
        #   player_bottom: y in [3.35, 6.7]
        #   player_top: y in [6.7, 10.05]
        # Rearcourt boundaries:
        #   player_bottom: y in [0, 3.35]
        #   player_top: y in [10.05, 13.4]
        
        fore_count = 0
        rear_count = 0
        left_count = 0
        right_count = 0
        total_frames = len(traj)

        for f in traj:
            cx, cy = f["court_x"], f["court_y"]
            
            # Left/Right bias (midline at 3.05m)
            if cx < 3.05:
                left_count += 1
            else:
                right_count += 1
                
            # Forecourt/Rearcourt occupancy
            if player_id == "player_bottom":
                if 3.35 <= cy <= 6.7:
                    fore_count += 1
                elif 0 <= cy < 3.35:
                    rear_count += 1
            else: # player_top
                if 6.7 < cy <= 10.05:
                    fore_count += 1
                elif 10.05 < cy <= 13.4:
                    rear_count += 1

        fore_pct = round((fore_count / total_frames) * 100, 1) if total_frames > 0 else 0.0
        rear_pct = round((rear_count / total_frames) * 100, 1) if total_frames > 0 else 0.0
        left_pct = round((left_count / total_frames) * 100, 1) if total_frames > 0 else 0.0
        right_pct = round((right_count / total_frames) * 100, 1) if total_frames > 0 else 0.0

        # Player stats payload
        stats["players"][player_id] = {
            "average_position": [round(float(avg_x), 2), round(float(avg_y), 2)],
            "variance": [round(float(var_x), 3), round(float(var_y), 3)],
            "distance_covered_meters": round(total_dist, 2),
            "average_speed_m_s": round(avg_speed, 2),
            "forecourt_occupancy_pct": fore_pct,
            "rearcourt_occupancy_pct": rear_pct,
            "left_side_bias_pct": left_pct,
            "right_side_bias_pct": right_pct,
            "heatmap": heatmap_list
        }

    return stats
