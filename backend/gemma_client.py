import os
import time
import requests
from dotenv import load_dotenv

# Load env variables
load_dotenv()

def generate_coaching_feedback(stats, hits):
    """
    Sends rally statistics and shot sequences to the Gemma model hosted on Fireworks AI,
    generating personalized tactical coaching feedback.
    
    Args:
        stats (dict): Stats dictionary computed from stats.py.
        hits (list): List of hit dictionaries.
        
    Returns:
        dict: {"feedback": str, "tokens_used": int, "latency_ms": int}
    """
    api_key = os.getenv("FIREWORKS_API_KEY")
    model = os.getenv("GEMMA_MODEL", "accounts/fireworks/models/gemma2-9b-it")

    if not api_key:
        print("Warning: FIREWORKS_API_KEY not found in environment.")
        return {
            "feedback": (
                "### Tactical Coaching Feedback (Fallback)\n\n"
                "**Unable to generate Gemma AI coaching report because `FIREWORKS_API_KEY` is missing in the backend `.env` file.**\n\n"
                "Here are some manual observations based on the stats:\n"
                f"- **Player Bottom** (Foreground) covered {stats['players']['player_bottom']['distance_covered_meters']:.1f}m. "
                f"They favored the {'left' if stats['players']['player_bottom']['left_side_bias_pct'] > 50 else 'right'} side "
                f"({max(stats['players']['player_bottom']['left_side_bias_pct'], stats['players']['player_bottom']['right_side_bias_pct'])}% occupancy).\n"
                f"- **Player Top** (Background) covered {stats['players']['player_top']['distance_covered_meters']:.1f}m. "
                f"They stayed in the rearcourt {stats['players']['player_top']['rearcourt_occupancy_pct']}% of the time.\n"
                "Please configure the Fireworks API key to retrieve full LLM tactical insights!"
            ),
            "tokens_used": 0,
            "latency_ms": 0
        }

    # Format the hit list into a readable string
    hit_sequence_str = ""
    for idx, hit in enumerate(hits):
        hit_sequence_str += f"  Shot {idx+1}: Timestamp {hit['timestamp']}s | Hitter: {hit['player_id']} | Position: ({hit['court_x']:.1f}m, {hit['court_y']:.1f}m)\n"

    # Build the prompt
    system_prompt = (
        "You are an elite, Olympic-level badminton singles tactical coach. Your task is to analyze the statistics "
        "of a single rally and provide professional, highly specific, and actionable tactical coaching feedback. "
        "Focus on court positioning, spatial distribution (forecourt/rearcourt bias, side bias), shot placement, "
        "and movement efficiency. Address both Player Bottom (Foreground) and Player Top (Background) in a constructive "
        "coaching tone. Do not give generic advice. Refer directly to the provided statistics and coordinate values."
    )

    user_prompt = f"""
Analyze this badminton rally. Here is the structured data:

### Rally Summary:
- **Duration:** {stats['rally_length_seconds']} seconds
- **Total Shots/Hits:** {stats['total_hits']}
- **Hit Frequency:** {stats['hit_frequency_per_sec']} shots/sec

### Player Bottom (Foreground) Statistics:
- **Average Position:** (x={stats['players']['player_bottom']['average_position'][0]}m, y={stats['players']['player_bottom']['average_position'][1]}m)
- **Distance Covered:** {stats['players']['player_bottom']['distance_covered_meters']} meters
- **Average Speed:** {stats['players']['player_bottom']['average_speed_m_s']} m/s
- **Court Occupancy:** Forecourt: {stats['players']['player_bottom']['forecourt_occupancy_pct']}%, Rearcourt: {stats['players']['player_bottom']['rearcourt_occupancy_pct']}%
- **Side Coverage Bias:** Left Side: {stats['players']['player_bottom']['left_side_bias_pct']}%, Right Side: {stats['players']['player_bottom']['right_side_bias_pct']}%

### Player Top (Background) Statistics:
- **Average Position:** (x={stats['players']['player_top']['average_position'][0]}m, y={stats['players']['player_top']['average_position'][1]}m)
- **Distance Covered:** {stats['players']['player_top']['distance_covered_meters']} meters
- **Average Speed:** {stats['players']['player_top']['average_speed_m_s']} m/s
- **Court Occupancy:** Forecourt: {stats['players']['player_top']['forecourt_occupancy_pct']}%, Rearcourt: {stats['players']['player_top']['rearcourt_occupancy_pct']}%
- **Side Coverage Bias:** Left Side: {stats['players']['player_top']['left_side_bias_pct']}%, Right Side: {stats['players']['player_top']['right_side_bias_pct']}%

### Shot Sequence:
{hit_sequence_str}

Please generate your coaching feedback. Format the output with clear headings, such as:
1. **Rally Overview & Pace Analysis** (How did the rally start/end, intensity)
2. **Player Bottom (Foreground) Assessment** (Strengths, weaknesses, position, movement)
3. **Player Top (Background) Assessment** (Strengths, weaknesses, position, movement)
4. **Key Tactical Turning Point** (Where did a player lose court position or make a bad placement)
5. **Actionable Training Drills** (1 short drill per player based on their tendencies in this rally)

Keep it professional, direct, and structured in Markdown.
"""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 1200
    }

    url = "https://api.fireworks.ai/inference/v1/chat/completions"

    t0 = time.time()
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        t_delta = int((time.time() - t0) * 1000)
        
        if response.status_code == 200:
            res_json = response.json()
            feedback = res_json["choices"][0]["message"]["content"]
            tokens_used = res_json.get("usage", {}).get("total_tokens", 0)
            return {
                "feedback": feedback,
                "tokens_used": tokens_used,
                "latency_ms": t_delta
            }
        else:
            print(f"Fireworks API Error: {response.status_code} - {response.text}")
            return {
                "feedback": f"### Tactical Coaching Feedback (Error)\n\nFireworks API returned status code {response.status_code}. Unable to retrieve Gemma coaching response.\n\nResponse details: {response.text[:200]}",
                "tokens_used": 0,
                "latency_ms": int((time.time() - t0) * 1000)
            }
    except Exception as e:
        t_delta = int((time.time() - t0) * 1000)
        print(f"Fireworks API Exception: {e}")
        return {
            "feedback": f"### Tactical Coaching Feedback (API Offline)\n\nRequest to Fireworks API timed out or failed. Check connection.\n\nError details: {str(e)}",
            "tokens_used": 0,
            "latency_ms": t_delta
        }
