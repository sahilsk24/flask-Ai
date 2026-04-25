from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime

app = Flask(__name__)
CORS(app)

decision_history = []

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy", "service": "AI Load Balancer"})

@app.route('/predict-server', methods=['POST'])
def predict_server():
    data = request.json

    user = data['user']
    servers = data['servers']

    avg_user_requests = user.get('avg_requests', 0)
    avg_user_response = user.get('avg_response', 0)

    # ✅ Filter only ACTIVE servers
    active_servers = [s for s in servers if s.get('status', 'ACTIVE').upper() == 'ACTIVE']

    # ✅ Guard: no active servers available
    if not active_servers:
        return jsonify({
            "selected_server": None,
            "selected_server_name": "No Active Servers",
            "confidence_score": 0,
            "current_decision": [],
            "previous_decisions": decision_history[-5:],
            "error": "All servers are inactive"
        }), 503

    best_server = None
    min_final_score = float('inf')
    current_scores = []

    for server in active_servers:  # ✅ only ACTIVE servers are scored
        server_id = server['server_id']
        cpu = server['cpu']
        memory = server.get('memory', 50)
        requests_count = server['requests']
        response = server['response']

        # Server load score
        server_score = (
            0.4 * cpu +
            0.3 * memory +
            0.2 * requests_count +
            0.1 * response
        )

        # User behavior penalty
        behavior_penalty = (
            0.2 * avg_user_requests +
            0.1 * avg_user_response
        )

        final_score = server_score + behavior_penalty

        current_scores.append({
            "server_id": server_id,
            "server_name": server.get('server_name', f'Server-{server_id}'),
            "status": server.get('status', 'ACTIVE'),  # ✅ include status in response
            "server_score": round(server_score, 2),
            "behavior_penalty": round(behavior_penalty, 2),
            "final_score": round(final_score, 2)
        })

        if final_score < min_final_score:
            min_final_score = final_score
            best_server = server_id

    # Save to decision history
    decision_entry = {
        "timestamp": datetime.now().isoformat(),
        "user_id": user['user_id'],
        "selected_server": best_server,
        "final_score": round(min_final_score, 2),
        "all_scores": current_scores
    }
    decision_history.append(decision_entry)

    # Keep only last 100 decisions
    if len(decision_history) > 100:
        decision_history.pop(0)

    return jsonify({
        "selected_server": best_server,
        "selected_server_name": next(
            (s['server_name'] for s in current_scores if s['server_id'] == best_server), None
        ),
        "confidence_score": round(min_final_score, 2),
        "current_decision": current_scores,
        "previous_decisions": decision_history[-5:]
    })


@app.route('/history', methods=['GET'])
def get_history():
    limit = request.args.get('limit', 10, type=int)
    return jsonify({
        "total_decisions": len(decision_history),
        "recent_decisions": decision_history[-limit:]
    })


@app.route('/clear-history', methods=['POST'])
def clear_history():
    global decision_history
    decision_history = []
    return jsonify({"message": "History cleared successfully"})


if __name__ == '__main__':
    print("🤖 AI Load Balancer starting on port 5000...")
    app.run(host='0.0.0.0', port=5000, debug=True)