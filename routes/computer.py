@game_bp.route('/api/computer/play', methods=['POST'])
def computer_play():
    data = request.json
    player_choice = data.get('choice')  # 'batu', 'gunting', 'kertas'
    
    choices = ['batu', 'gunting', 'kertas']
    computer_choice = random.choice(choices)
    
    # Determine winner
    result = determine_winner({'player': player_choice, 'computer': computer_choice})
    
    # Update leaderboard
    if result['winner'] == 'player':
        update_leaderboard(data.get('user_id'), data.get('player_name'), 1)
    
    return jsonify({
        'player_choice': player_choice,
        'computer_choice': computer_choice,
        'result': result
    })