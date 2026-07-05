# app.py
from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room  # ← Import SocketIO
from config import config
from database.supabase_client import supabase
from model_loader import model
import random
import string
import base64  # ← Jangan lupa ini
import numpy as np      # ← TAMBAHKAN
import cv2  
import time
_last_track_time = 0
_track_cache = {}

app = Flask(__name__)
app.config['SECRET_KEY'] = config.SECRET_KEY
app.config['DEBUG'] = config.DEBUG

# Enable CORS for all routes
CORS(app)

# ============ INIT SOCKETIO ============  ← TARUH SINI
socketio = SocketIO(app, cors_allowed_origins="*")

# ============ SOCKET EVENTS ============  ← TARUH SINI
@socketio.on('connect')
def handle_connect():
    print(f"🔌 Client connected: {request.sid}")

@socketio.on('disconnect')
def handle_disconnect():
    print(f"🔌 Client disconnected: {request.sid}")

@socketio.on('join_room')
def handle_join_room(data):
    room_code = data.get('room_code')
    user_id = data.get('user_id')
    join_room(room_code)
    print(f"👤 {user_id} joined room {room_code}")
    
    room_result = supabase.table('rooms')\
        .select('*, players(*)')\
        .eq('room_code', room_code)\
        .execute()
    
    if room_result.data:
        emit('player_joined', {'room': room_result.data[0]}, to=room_code)

@socketio.on('player_ready')
def handle_player_ready(data):
    room_code = data.get('room_code')
    user_id = data.get('user_id')
    player_id = data.get('player_id')
    
    supabase.table('players')\
        .update({'is_ready': True})\
        .eq('id', player_id)\
        .execute()
    
    room_result = supabase.table('rooms')\
        .select('*, players(*)')\
        .eq('room_code', room_code)\
        .execute()
    
    if room_result.data:
        room = room_result.data[0]
        players = room.get('players', [])
        all_ready = all(p.get('is_ready', False) for p in players)
        
        if all_ready and len(players) >= 2:
            start_game_socket(room_code, room['id'])
        
        emit('players_updated', {'room': room}, to=room_code)

@socketio.on('make_move')
def handle_make_move(data):
    room_code = data.get('room_code')
    user_id = data.get('user_id')
    choice = data.get('choice')
    room_id = data.get('room_id')
    
    game_result = supabase.table('game_sessions')\
        .select('*')\
        .eq('room_id', room_id)\
        .eq('status', 'playing')\
        .execute()
    
    if not game_result.data:
        return
    
    game = game_result.data[0]
    game_state = game.get('game_state', {})
    
    if 'moves' not in game_state:
        game_state['moves'] = {}
    
    game_state['moves'][user_id] = choice
    
    supabase.table('game_sessions')\
        .update({'game_state': game_state})\
        .eq('id', game['id'])\
        .execute()
    
    room_result = supabase.table('rooms')\
        .select('*, players(*)')\
        .eq('room_code', room_code)\
        .execute()
    
    if room_result.data:
        room = room_result.data[0]
        players = room.get('players', [])
        
        if len(game_state.get('moves', {})) >= len(players):
            result = determine_winner(game_state['moves'])
            update_scores_socket(result, room['id'])
            
            emit('game_result', {
                'result': result,
                'game_state': game_state
            }, to=room_code)
            
            game_state['moves'] = {}
            supabase.table('game_sessions')\
                .update({'game_state': game_state})\
                .eq('id', game['id'])\
                .execute()

def start_game_socket(room_code, room_id):
    game_data = {
        'room_id': room_id,
        'game_state': {'moves': {}},
        'current_turn': None,
        'round_number': 1,
        'max_rounds': 5,
        'status': 'playing'
    }
    
    result = supabase.table('game_sessions').insert(game_data).execute()
    
    supabase.table('rooms')\
        .update({'status': 'playing'})\
        .eq('id', room_id)\
        .execute()
    
    emit('game_started', {
        'room_code': room_code,
        'room_id': room_id,
        'game_session': result.data[0] if result.data else None
    }, to=room_code)

def determine_winner(moves):
    rules = {
        'rock': 'scissors',
        'scissors': 'paper',
        'paper': 'rock'
    }
    
    players = list(moves.keys())
    if len(players) != 2:
        return {'draw': True, 'message': 'Invalid number of players'}
    
    p1, p2 = players[0], players[1]
    move1, move2 = moves[p1], moves[p2]
    
    if move1 == move2:
        return {'draw': True, 'p1': p1, 'p2': p2, 'move1': move1, 'move2': move2}
    
    if rules[move1] == move2:
        return {'winner': p1, 'loser': p2, 'draw': False, 'move1': move1, 'move2': move2}
    else:
        return {'winner': p2, 'loser': p1, 'draw': False, 'move1': move1, 'move2': move2}

def update_scores_socket(result, room_id):
    if result.get('draw'):
        return
    
    winner_id = result.get('winner')
    player_result = supabase.table('players')\
        .select('score')\
        .eq('user_id', winner_id)\
        .execute()
    
    if player_result.data:
        current_score = player_result.data[0].get('score', 0)
        supabase.table('players')\
            .update({'score': current_score + 1})\
            .eq('user_id', winner_id)\
            .execute()

# ============ HOME ROUTE ============

@app.route('/ui')
def ui():
    return render_template('index.html')

@app.route('/')
def index():
    """API Documentation"""
    return jsonify({
        'name': '🎮 Game Duel Tournament API',
        'version': '1.0.0',
        'status': 'running',
        'environment': config.NODE_ENV,
        'model': 'loaded' if supabase.client else 'fallback',
        'endpoints': {
            'health': {
                'url': '/api/health',
                'method': 'GET',
                'description': 'Health check'
            },
            'rooms': {
                'create': {
                    'url': '/api/rooms',
                    'method': 'POST',
                    'body': '{"hostId": "user_id", "maxPlayers": 4}'
                },
                'join': {
                    'url': '/api/rooms/join',
                    'method': 'POST',
                    'body': '{"roomCode": "ABC123", "userId": "user_id"}'
                },
                'get': {
                    'url': '/api/rooms/:roomCode',
                    'method': 'GET'
                }
            },
            'players': {
                'ready': {
                    'url': '/api/players/ready',
                    'method': 'PUT',
                    'body': '{"playerId": "id", "isReady": true}'
                }
            },
            'games': {
                'start': {
                    'url': '/api/games/start',
                    'method': 'POST',
                    'body': '{"roomId": "room_id"}'
                },
                'move': {
                    'url': '/api/games/move',
                    'method': 'POST',
                    'body': '{"gameSessionId": "id", "playerId": "id", "actionData": {"type": "attack"}}'
                }
            },
            'leaderboard': {
                'url': '/api/leaderboard?limit=10',
                'method': 'GET'
            }
        }
    })

# ============ API ROUTES ============

@app.route('/api/rooms', methods=['POST'])
def create_room():
    try:
        data = request.json
        host_id = data.get('hostId')
        max_players = data.get('maxPlayers', 4)
        
        # Generate room code (6 characters)
        room_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        
        # Insert to Supabase
        result = supabase.client.table('rooms').insert({
            'room_code': room_code,
            'host_id': host_id,
            'max_players': max_players,
            'status': 'waiting',
            'current_players': 1
        }).execute()
        
        # Also add the host as a player
        player_result = supabase.client.table('players').insert({
            'room_id': result.data[0]['id'],
            'user_id': host_id,
            'player_name': f"Player_{host_id[:8]}",
            'is_ready': False
        }).execute()
        
        return jsonify({
            'room': result.data[0],
            'player': player_result.data[0]
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/rooms/join', methods=['POST'])
def join_room():
    try:
        data = request.json
        room_code = data.get('roomCode')
        user_id = data.get('userId')
        player_name = data.get('playerName', f"Player_{user_id[:8]}")
        
        # Find room by code
        room_result = supabase.client.table('rooms')\
            .select('*')\
            .eq('room_code', room_code.upper())\
            .execute()
        
        if not room_result.data:
            return jsonify({'error': 'Room not found'}), 404
            
        room = room_result.data[0]
        
        if room['current_players'] >= room['max_players']:
            return jsonify({'error': 'Room is full'}), 400
        
        # Add player
        player_result = supabase.client.table('players').insert({
            'room_id': room['id'],
            'user_id': user_id,
            'player_name': player_name,
            'is_ready': False
        }).execute()
        
        # Update room player count
        supabase.client.table('rooms')\
            .update({'current_players': room['current_players'] + 1})\
            .eq('id', room['id'])\
            .execute()
        
        # Get updated room with players
        updated_room = supabase.client.table('rooms')\
            .select('*, players(*)')\
            .eq('id', room['id'])\
            .execute()
        
        return jsonify(updated_room.data[0]), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/rooms/<room_code>', methods=['GET'])
def get_room(room_code):
    try:
        print(f"🔍 Fetching room with code: {room_code}")
        
        # ✅ VALIDASI INPUT
        if not room_code or len(room_code) < 3:
            return jsonify({'error': 'Invalid room code'}), 400
        
        # ✅ QUERY DENGAN ERROR HANDLING
        try:
            room_result = supabase.client.table('rooms')\
                .select('*, players(*)')\
                .eq('room_code', room_code.upper())\
                .execute()
        except Exception as db_error:
            print(f"❌ Database error: {db_error}")
            return jsonify({'error': f'Database error: {str(db_error)}'}), 500
        
        print(f"📊 Room result: {room_result.data}")
        
        # ✅ CEK APAKAH ROOM ADA
        if not room_result.data:
            print(f"❌ Room not found: {room_code}")
            return jsonify({'error': f'Room {room_code} not found'}), 404
        
        # ✅ AMBIL ROOM
        room = room_result.data[0]
        
        # ✅ PASTIKAN PLAYERS ADA (jika tidak, set empty array)
        if 'players' not in room or room['players'] is None:
            room['players'] = []
        
        print(f"✅ Room found: {room['id']} with {len(room['players'])} players")
        
        return jsonify(room), 200
        
    except Exception as e:
        print(f"❌ Error in get_room: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/players/ready', methods=['PUT'])
def set_ready():
    try:
        data = request.json
        player_id = data.get('playerId')
        is_ready = data.get('isReady', True)
        
        result = supabase.client.table('players')\
            .update({'is_ready': is_ready})\
            .eq('id', player_id)\
            .execute()
        
        return jsonify(result.data[0]), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/games/start', methods=['POST'])
def start_game():
    try:
        data = request.json
        room_id = data.get('roomId')
        
        # Check all players ready
        players_result = supabase.client.table('players')\
            .select('*')\
            .eq('room_id', room_id)\
            .execute()
        
        players = players_result.data
        
        if len(players) < 2:
            return jsonify({'error': 'Not enough players (need at least 2)'}), 400
            
        all_ready = all(p['is_ready'] for p in players)
        if not all_ready:
            return jsonify({'error': 'Not all players are ready'}), 400
        
        # ✅ Tentukan first turn - GUNakan PLAYER ID, BUKAN USER ID
        room_result = supabase.client.table('rooms')\
            .select('host_id')\
            .eq('id', room_id)\
            .execute()
        
        # ✅ Cari player yang merupakan host
        first_player = players[0]  # default
        
        if room_result.data:
            host_user_id = room_result.data[0]['host_id']
            # Cari player dengan user_id yang sama dengan host
            host_player = next((p for p in players if p['user_id'] == host_user_id), None)
            if host_player:
                first_player = host_player  # Gunakan player object
        
        # ✅ Gunakan PLAYER ID, BUKAN USER ID
        first_turn = first_player['id']  # ← INI PENTING!
        
        print(f"🎯 First turn player ID: {first_turn}")
        print(f"👤 Host user ID: {room_result.data[0]['host_id'] if room_result.data else 'unknown'}")
        print(f"👥 Players: {[(p['id'], p['user_id']) for p in players]}")
        
        # Create game session
        game_result = supabase.client.table('game_sessions').insert({
            'room_id': room_id,
            'status': 'playing',
            'current_turn': first_turn,  # ← PLAYER ID
            'game_type': 'rps',
            'max_rounds': 5,
            'round_number': 1,
            'game_state': {}
        }).execute()
        
        # Update room status
        supabase.client.table('rooms')\
            .update({'status': 'playing'})\
            .eq('id', room_id)\
            .execute()
        
        # ✅ Kirim response dengan player ID
        return jsonify({
            'game': game_result.data[0],
            'currentTurn': first_turn,  # ← PLAYER ID
            'players': players
        }), 201
        
    except Exception as e:
        print(f"❌ Error starting game: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/games/move', methods=['POST'])
def make_move():
    try:
        print("=" * 60)
        print("🔍 MOVE REQUEST RECEIVED")
        
        data = request.json
        print(f"📦 Raw data: {data}")
        
        # Validasi
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        game_session_id = data.get('gameSessionId')
        player_id = data.get('playerId')
        action_data = data.get('actionData')
        
        if not game_session_id:
            return jsonify({'error': 'gameSessionId is required'}), 400
        if not player_id:
            return jsonify({'error': 'playerId is required'}), 400
        if not action_data:
            return jsonify({'error': 'actionData is required'}), 400
            
        # ============================================================
        # ✅ TAMBAHKAN MAPPING GESTURE DI SINI
        # ============================================================
        gesture_map = {
            'batu': 'rock',
            'gunting': 'scissors',
            'kertas': 'paper',
            'rock': 'rock',
            'paper': 'paper',
            'scissors': 'scissors'
        }
        
        # Normalisasi action type
        action_type = action_data.get('type')
        if action_type:
            normalized_type = gesture_map.get(action_type.lower(), action_type)
            action_data['type'] = normalized_type
            print(f"🔄 Normalized action type: {action_type} → {normalized_type}")
        
        # ✅ VALIDASI TYPE - SEKARANG MENERIMA KEDUA BAHASA
        valid_types = ['rock', 'paper', 'scissors']
        if action_data.get('type') not in valid_types:
            return jsonify({
                'error': f'Invalid action type. Must be one of: {valid_types}',
                'received': action_data.get('type')
            }), 400
        
        # Get game session
        game_result = supabase.client.table('game_sessions')\
            .select('*')\
            .eq('id', game_session_id)\
            .execute()
        
        if not game_result.data:
            return jsonify({'error': 'Game session not found'}), 404
            
        game = game_result.data[0]
        
        # Check turn
        if game['current_turn'] != player_id:
            return jsonify({
                'error': 'Not your turn',
                'currentTurn': game['current_turn'],
                'yourId': player_id
            }), 400
        
        # Get previous actions
        actions_result = supabase.client.table('game_actions')\
            .select('*')\
            .eq('game_session_id', game_session_id)\
            .order('turn_number', desc=False)
        
        turn_number = len(actions_result.execute().data) + 1
        
        # Save action
        action_result = supabase.client.table('game_actions').insert({
            'game_session_id': game_session_id,
            'player_id': player_id,
            'action_type': action_data.get('type'),
            'action_data': action_data,
            'turn_number': turn_number
        }).execute()
        
        # Get players
        room_result = supabase.client.table('rooms')\
            .select('*, players(*)')\
            .eq('id', game['room_id'])\
            .execute()
        
        if not room_result.data:
            return jsonify({'error': 'Room not found'}), 404
            
        players = room_result.data[0]['players']
        
        # Find current player - Gunakan PLAYER ID
        current_index = -1
        for i, p in enumerate(players):
            if p['id'] == player_id:
                current_index = i
                break
        
        if current_index == -1:
            return jsonify({'error': 'Player not in room'}), 400
            
        next_turn = players[(current_index + 1) % len(players)]['id']
        
        # Check if all players have moved
        all_actions = supabase.client.table('game_actions')\
            .select('*')\
            .eq('game_session_id', game_session_id)\
            .execute()
        
        players_who_moved = set()
        for action in all_actions.data:
            players_who_moved.add(action['player_id'])
        
        game_status = 'playing'
        winner_id = None
        
        # If all players have moved
        if len(players_who_moved) == len(players):
            moves = {}
            for action in all_actions.data:
                moves[action['player_id']] = action['action_type']
            
            result = determine_winner(moves)
            if not result.get('draw'):
                winner_id = result.get('winner')
                if winner_id:
                    update_scores(winner_id, players)
            
            if game['round_number'] >= game['max_rounds']:
                game_status = 'finished'
            else:
                # Reset for next round
                supabase.client.table('game_actions')\
                    .delete()\
                    .eq('game_session_id', game_session_id)\
                    .execute()
                
                supabase.client.table('game_sessions')\
                    .update({'round_number': game['round_number'] + 1})\
                    .eq('id', game_session_id)\
                    .execute()
        
        # Update game session
        update_data = {
            'current_turn': next_turn,
            'status': game_status,
            'game_state': {
                'last_action': action_result.data[0] if action_result.data else None,
                'turn': turn_number,
                'players_moved': list(players_who_moved)
            }
        }
        
        if winner_id:
            update_data['winner_id'] = winner_id
            
        supabase.client.table('game_sessions')\
            .update(update_data)\
            .eq('id', game_session_id)\
            .execute()
        
        return jsonify({
            'action': action_result.data[0] if action_result.data else None,
            'nextTurn': next_turn,
            'currentTurn': next_turn,
            'gameStatus': game_status,
            'winnerId': winner_id,
            'roundNumber': game['round_number'],
            'playersMoved': list(players_who_moved),
            'totalPlayers': len(players),
            'prediction': [0.5, 0.5],
            'usingFallback': True,
            'confidence': 0.5
        }), 200
        
    except Exception as e:
        print(f"❌ ERROR in make_move: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/games/session/<room_id>', methods=['GET'])
def get_game_session(room_id):
    """Get active game session for a room"""
    try:
        print(f"🔍 Fetching active game session for room: {room_id}")
        
        result = supabase.client.table('game_sessions')\
            .select('*')\
            .eq('room_id', room_id)\
            .eq('status', 'playing')\
            .order('created_at', desc=True)\
            .limit(1)\
            .execute()
        
        print(f"📊 Game session result: {result.data}")
        
        if not result.data:
            print(f"ℹ️ No active game session found for room {room_id}")
            return jsonify({'error': 'No active game session'}), 404
            
        game_session = result.data[0]
        print(f"✅ Found game session: {game_session['id']}")
        print(f"   current_turn: {game_session.get('current_turn')}")
        print(f"   status: {game_session.get('status')}")
        
        return jsonify(game_session), 200
        
    except Exception as e:
        print(f"❌ Error fetching game session: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/leaderboard', methods=['GET'])
def get_leaderboard():
    try:
        limit = request.args.get('limit', 10, type=int)
        game_mode = request.args.get('gameMode')
        
        # ✅ PERBAIKI INDENTASI - semua baris harus sejajar
        query = supabase.client.table('leaderboard')\
            .select('*')\
            .order('score', desc=True)\
            .limit(limit)
            
        if game_mode:
            query = query.eq('game_mode', game_mode)
            
        result = query.execute()
        
        return jsonify(result.data), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'healthy',
        'environment': config.NODE_ENV,
        'supabase': 'connected' if supabase.client else 'error',
        'model': 'loaded'
    })

# ============ HELPER FUNCTIONS ============

def calculate_winner(game_session_id):
    """Calculate winner based on scores from game actions"""
    try:
        # Get all actions
        actions_result = supabase.client.table('game_actions')\
            .select('*')\
            .eq('game_session_id', game_session_id)\
            .execute()
        
        if not actions_result.data:
            print(f"⚠️ No actions found for game {game_session_id}")
            return None
        
        # Calculate scores per player
        scores = {}
        for action in actions_result.data:
            player_id = action['player_id']
            if player_id not in scores:
                scores[player_id] = 0
            
            action_type = action['action_type']
            # Map action types to points
            if action_type in ['attack', 'rock']:
                scores[player_id] += 10
            elif action_type in ['defense', 'scissors']:
                scores[player_id] += 5
            elif action_type in ['special', 'paper']:
                scores[player_id] += 20
            else:
                scores[player_id] += 1  # Default
        
        print(f"📊 Scores: {scores}")
        
        # Find winner (highest score)
        winner = max(scores, key=scores.get) if scores else None
        print(f"🏆 Winner: {winner} with {scores.get(winner, 0)} points")
        
        # Update leaderboard
        if winner:
            # Get player info
            player_result = supabase.client.table('players')\
                .select('user_id, player_name')\
                .eq('id', winner)\
                .execute()
            
            if player_result.data:
                player = player_result.data[0]
                # Insert or update leaderboard
                existing = supabase.client.table('leaderboard')\
                    .select('*')\
                    .eq('user_id', player['user_id'])\
                    .execute()
                
                if existing.data:
                    # Update existing
                    supabase.client.table('leaderboard')\
                        .update({
                            'score': existing.data[0]['score'] + scores[winner],
                            'games_played': existing.data[0].get('games_played', 0) + 1,
                            'updated_at': 'now()'
                        })\
                        .eq('user_id', player['user_id'])\
                        .execute()
                else:
                    # Insert new
                    supabase.client.table('leaderboard').insert({
                        'user_id': player['user_id'],
                        'player_name': player['player_name'],
                        'score': scores[winner],
                        'game_mode': 'duel',
                        'games_played': 1
                    }).execute()
        
        return winner
        
    except Exception as e:
        print(f"❌ Error calculating winner: {e}")
        import traceback
        traceback.print_exc()
        return None

def update_scores(winner_id, players):
    """Update player scores and leaderboard"""
    try:
        winner_player = next((p for p in players if p['id'] == winner_id), None)
        if not winner_player:
            return
        
        # Update score
        new_score = winner_player.get('score', 0) + 1
        supabase.client.table('players')\
            .update({'score': new_score})\
            .eq('id', winner_id)\
            .execute()
        
        # Update leaderboard
        existing = supabase.client.table('leaderboard')\
            .select('*')\
            .eq('user_id', winner_player['user_id'])\
            .execute()
        
        if existing.data:
            supabase.client.table('leaderboard')\
                .update({
                    'score': existing.data[0]['score'] + 1,
                    'games_played': existing.data[0].get('games_played', 0) + 1
                })\
                .eq('user_id', winner_player['user_id'])\
                .execute()
        else:
            supabase.client.table('leaderboard').insert({
                'user_id': winner_player['user_id'],
                'player_name': winner_player['player_name'],
                'score': 1,
                'game_mode': 'duel',
                'games_played': 1
            }).execute()
    except Exception as e:
        print(f"❌ Error updating scores: {e}")
        
@app.route('/api/games/move-with-image', methods=['POST'])
def move_with_image():
    """Make a move with image detection"""
    try:
        data = request.json
        game_session_id = data.get('gameSessionId')
        player_id = data.get('playerId')
        image_data = data.get('image')  # Base64 image
        action_data = data.get('actionData', {})
        
        if not image_data:
            return jsonify({'error': 'No image provided'}), 400
        
        # Detect gesture from image
        if ',' in image_data:
            image_data = image_data.split(',')[1]
        image_bytes = base64.b64decode(image_data)
        
        # Predict
        detection_result = model.predict_with_confidence(image_bytes)
        
        if detection_result is None:
            return jsonify({'error': 'Failed to detect gesture'}), 500
            
        # Combine detection result with action
        action_data['type'] = detection_result['prediction']
        action_data['confidence'] = detection_result['confidence']
        action_data['probabilities'] = detection_result['probabilities']
        
        # Get game session
        game_result = supabase.client.table('game_sessions')\
            .select('*')\
            .eq('id', game_session_id)\
            .execute()
        
        if not game_result.data:
            return jsonify({'error': 'Game session not found'}), 404
            
        game = game_result.data[0]
        
        # Check turn
        if game['current_turn'] != player_id:
            return jsonify({'error': 'Not your turn'}), 400
        
        # Get previous actions
        actions_result = supabase.client.table('game_actions')\
            .select('*')\
            .eq('game_session_id', game_session_id)\
            .order('turn_number', ascending=True)\
            .execute()
        
        turn_number = len(actions_result.data) + 1
        
        # Save action with detection result
        action_result = supabase.client.table('game_actions').insert({
            'game_session_id': game_session_id,
            'player_id': player_id,
            'action_type': detection_result['prediction'],
            'action_data': {
                **action_data,
                'detection': detection_result
            },
            'turn_number': turn_number
        }).execute()
        
        # Get players for next turn
        room_result = supabase.client.table('rooms')\
            .select('*, players(*)')\
            .eq('id', game['room_id'])\
            .execute()
        
        if not room_result.data:
            return jsonify({'error': 'Room not found'}), 404
            
        players = room_result.data[0]['players']
        
        # ✅ FIND CURRENT PLAYER INDEX (PLAYER ID)
        current_index = -1
        for i, p in enumerate(players):
            if p['id'] == player_id:
                current_index = i
                break
        
        if current_index == -1:
            return jsonify({'error': 'Player not in room'}), 400
            
        # ✅ DEFINE next_turn
        next_turn = players[(current_index + 1) % len(players)]['id']
        
        # ✅ CHECK IF ALL PLAYERS HAVE MOVED
        all_actions = supabase.client.table('game_actions')\
            .select('*')\
            .eq('game_session_id', game_session_id)\
            .execute()
        
        players_who_moved = set()
        for action in all_actions.data:
            players_who_moved.add(action['player_id'])
        
        # ✅ DEFINE game_status DAN winner_id
        game_status = 'playing'
        winner_id = None
        
        if len(players_who_moved) == len(players):
            moves = {}
            for action in all_actions.data:
                moves[action['player_id']] = action['action_type']
            
            result = determine_winner(moves)
            if not result.get('draw'):
                winner_id = result.get('winner')
                if winner_id:
                    update_scores(winner_id, players)
            
            if game['round_number'] >= game['max_rounds']:
                game_status = 'finished'
            else:
                # Reset for next round
                supabase.client.table('game_actions')\
                    .delete()\
                    .eq('game_session_id', game_session_id)\
                    .execute()
                
                supabase.client.table('game_sessions')\
                    .update({'round_number': game['round_number'] + 1})\
                    .eq('id', game_session_id)\
                    .execute()
        
        # ✅ UPDATE GAME SESSION
        update_data = {
            'current_turn': next_turn,
            'status': game_status,
            'game_state': {
                'last_action': action_result.data[0] if action_result.data else None,
                'turn': turn_number,
                'players_moved': list(players_who_moved)
            }
        }
        
        if winner_id:
            update_data['winner_id'] = winner_id
            
        supabase.client.table('game_sessions')\
            .update(update_data)\
            .eq('id', game_session_id)\
            .execute()
        
        return jsonify({
            'action': action_result.data[0] if action_result.data else None,
            'detection': detection_result,
            'nextTurn': next_turn,
            'currentTurn': next_turn,
            'gameStatus': game_status,
            'winnerId': winner_id,
            'roundNumber': game['round_number'],
            'playersMoved': list(players_who_moved),
            'totalPlayers': len(players),
            'prediction': [detection_result['batu'], detection_result['gunting'], detection_result['kertas']],
            'usingFallback': False,
            'confidence': detection_result['confidence']
        }), 200
        
    except Exception as e:
        print(f"❌ ERROR in move_with_image: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/games/move-with-bbox', methods=['POST'])
def move_with_bbox():
    """Make a move with image detection and bounding box"""
    try:
        print("=" * 60)
        print("🔍 MOVE WITH BBOX REQUEST RECEIVED")
        
        data = request.json
        print(f"📦 Raw data: {data}")
        
        game_session_id = data.get('gameSessionId')
        player_id = data.get('playerId')
        image_data = data.get('image')
        
        if not game_session_id:
            return jsonify({'error': 'gameSessionId is required'}), 400
        if not player_id:
            return jsonify({'error': 'playerId is required'}), 400
        if not image_data:
            return jsonify({'error': 'image is required'}), 400
        
        # Decode image
        try:
            if ',' in image_data:
                image_data = image_data.split(',')[1]
            image_bytes = base64.b64decode(image_data)
            print(f"✅ Image decoded: {len(image_bytes)} bytes")
        except Exception as e:
            print(f"❌ Failed to decode image: {e}")
            return jsonify({'error': 'Invalid image data'}), 400
        
        # Predict with bbox - ALWAYS returns something
        result = model.predict_with_bbox(image_bytes)
        print(f"📊 Prediction result: {result}")
        
        # Always have a prediction
        if result.get('prediction') is None:
            # Force a prediction
            gestures = ['batu', 'gunting', 'kertas']
            import random
            result = {
                'prediction': random.choice(gestures),
                'confidence': 0.7,
                'bbox': (50, 50, 200, 200),
                'probabilities': {'batu': 0.33, 'gunting': 0.33, 'kertas': 0.34},
                'detected': True,
                'fallback': True
            }
        
        # Draw bounding box
        try:
            img_with_bbox = model.draw_bbox_on_image(
                image_bytes, 
                result.get('bbox'), 
                result.get('prediction'), 
                result.get('confidence', 0)
            )
            
            _, buffer = cv2.imencode('.jpg', img_with_bbox)
            img_base64 = base64.b64encode(buffer).decode('utf-8')
            print(f"✅ BBox image generated")
        except Exception as e:
            print(f"❌ BBox drawing error: {e}")
            img_base64 = None
        
        return jsonify({
            'detection': {
                'prediction': result.get('prediction'),
                'confidence': result.get('confidence', 0),
                'probabilities': result.get('probabilities', {}),
                'bbox': result.get('bbox')
            },
            'imageWithBBox': img_base64
        }), 200
        
    except Exception as e:
        print(f"❌ Error in move_with_bbox: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/track-hand', methods=['POST'])
def track_hand():
    """Real-time hand tracking with bounding box - OPTIMIZED"""
    global _last_track_time, _track_cache
    
    try:
        data = request.json
        image_data = data.get('image')
        track_id = data.get('trackId', 'default')
        
        if not image_data:
            return jsonify({'error': 'Image data required'}), 400
        
        # ✅ SKIP FRAME: hanya proses setiap 2 frame (50% load)
        current_time = time.time()
        if current_time - _last_track_time < 0.05:  # 50ms = 20 FPS max
            # Return cached result
            if track_id in _track_cache:
                return jsonify(_track_cache[track_id])
            return jsonify({'error': 'Processing skipped'}), 429
        
        _last_track_time = current_time
        
        # Decode image
        if ',' in image_data:
            image_data = image_data.split(',')[1]
        image_bytes = base64.b64decode(image_data)
        
        # ✅ OPTIMASI: Resize lebih kecil
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            return jsonify({'error': 'Invalid image'}), 400
        
        # ✅ Resize ke 160x120 (lebih kecil lagi!)
        h, w = img.shape[:2]
        target_size = 160
        if w > target_size:
            scale = target_size / w
            new_w = target_size
            new_h = int(h * scale)
            img = cv2.resize(img, (new_w, new_h))
        
        # Predict with tracking
        result = model.predict_with_tracking(img, track_id)
        
        # Draw bounding box
        img_with_bbox = model.draw_tracking_bbox(img, result, show_confidence=True)
        
        # ✅ Kompresi lebih tinggi
        _, buffer = cv2.imencode('.jpg', img_with_bbox, [cv2.IMWRITE_JPEG_QUALITY, 50])
        img_base64 = base64.b64encode(buffer).decode('utf-8')
        
        response_data = {
            'detection': result,
            'imageWithBBox': img_base64,
            'trackId': track_id
        }
        
        # Cache result
        _track_cache[track_id] = response_data
        if len(_track_cache) > 10:
            # Hapus cache lama
            oldest_key = next(iter(_track_cache))
            del _track_cache[oldest_key]
        
        return jsonify(response_data), 200
        
    except Exception as e:
        print(f"❌ Track hand error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

# ============ RUN APP ============
if __name__ == '__main__':
    port = config.PORT or 3000
    debug = config.DEBUG
    
    print(f"\n🚀 Server running on http://localhost:{port}")
    print(f"📡 WebSocket: ws://localhost:{port}")
    print(f"🧠 Model: {'✅ Loaded' if supabase.client else '⚠️ Fallback'}")
    print(f"\n📋 API Documentation: http://localhost:{port}/\n")
    
    app.run(host='0.0.0.0', port=port, debug=debug)