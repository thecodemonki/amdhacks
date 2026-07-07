import os
import json
import time

def route_rally(stats, history_file=None):
    """
    Evaluates rally complexity to decide whether to handle it locally
    or escalate to the Gemma LLM on Fireworks AI.
    
    Args:
        stats (dict): The stats dictionary output from compute_stats.
        history_file (str, optional): Path to the router history log file.
        
    Returns:
        dict: Routing decision containing:
              {"complexity_score": float, "routed_to": str, "coaching_feedback": str, "logged_to": str}
    """
    total_hits = stats["total_hits"]
    duration = stats["rally_length_seconds"]
    
    # Extract player position variances
    var_top_x, var_top_y = stats["players"]["player_top"]["variance"]
    var_bot_x, var_bot_y = stats["players"]["player_bottom"]["variance"]
    
    sum_variance = var_top_x + var_top_y + var_bot_x + var_bot_y
    
    # Calculate complexity score
    # 0.3 per hit + 0.1 per second + 1.5 * sum of spatial variances
    raw_score = (0.3 * total_hits) + (0.1 * duration) + (1.5 * sum_variance)
    complexity_score = round(min(10.0, max(0.0, raw_score)), 1)
    
    # Routing threshold
    threshold = 4.0
    routed_to = "gemma" if complexity_score >= threshold else "local"
    
    coaching_feedback = ""
    if routed_to == "local":
        # Generate a beautiful local coaching template
        dist_bot = stats["players"]["player_bottom"]["distance_covered_meters"]
        speed_bot = stats["players"]["player_bottom"]["average_speed_m_s"]
        dist_top = stats["players"]["player_top"]["distance_covered_meters"]
        speed_top = stats["players"]["player_top"]["average_speed_m_s"]
        
        coaching_feedback = (
            "### Local Stats Coaching Summary\n\n"
            f"**Rally Classification:** Low-Complexity Rally (Score: {complexity_score}/10)\n\n"
            f"This was a brief, straightforward rally lasting **{duration:.1f} seconds** with **{total_hits} shots** exchanged.\n\n"
            f"- **Player Bottom** (Foreground) covered **{dist_bot:.1f} meters** (avg speed: {speed_bot:.1f} m/s) with a forecourt "
            f"occupancy of {stats['players']['player_bottom']['forecourt_occupancy_pct']}%.\n"
            f"- **Player Top** (Background) covered **{dist_top:.1f} meters** (avg speed: {speed_top:.1f} m/s) with a forecourt "
            f"occupancy of {stats['players']['player_top']['forecourt_occupancy_pct']}%.\n\n"
            "**Coach's Tactical Insight:**\n"
            "Due to the short length of the exchange, neither player was forced out of position. "
            "Players remained primarily centered near their respective base positions. Focus on executing deep "
            "clears or drop shots in future exchanges to increase movement variance and create opening spaces."
        )

    decision = {
        "complexity_score": complexity_score,
        "routed_to": routed_to,
        "coaching_feedback": coaching_feedback
    }

    # Log the decision in the history
    if history_file:
        log_entry = {
            "rally_id": stats["rally_id"],
            "timestamp": time.time(),
            "complexity_score": complexity_score,
            "routed_to": routed_to,
            "duration": duration,
            "total_hits": total_hits,
            "tokens_used": 0 if routed_to == "local" else None, # Will be filled after LLM completes
            "latency_ms": 0 if routed_to == "local" else None   # Will be filled after LLM completes
        }
        
        history_data = []
        if os.path.exists(history_file):
            try:
                with open(history_file, "r") as f:
                    history_data = json.load(f)
            except Exception:
                pass
                
        history_data.append(log_entry)
        
        try:
            with open(history_file, "w") as f:
                json.dump(history_data, f, indent=2)
            decision["logged_to"] = history_file
        except Exception as e:
            print(f"Error logging routing decision: {e}")

    return decision

def update_routing_log_metrics(rally_id, tokens_used, latency_ms, history_file):
    """
    Updates the log entry for a routed rally with actual token usage and response latency.
    """
    if not history_file or not os.path.exists(history_file):
        return
        
    try:
        with open(history_file, "r") as f:
            history_data = json.load(f)
            
        for entry in reversed(history_data):
            if entry["rally_id"] == rally_id and entry["routed_to"] == "gemma":
                entry["tokens_used"] = tokens_used
                entry["latency_ms"] = int(latency_ms)
                break
                
        with open(history_file, "w") as f:
            json.dump(history_data, f, indent=2)
    except Exception as e:
        print(f"Error updating routing metrics log: {e}")
