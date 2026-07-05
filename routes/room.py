from flask import Blueprint, request, jsonify, session
from database.supabase_client import supabase
import uuid
import random
import string

rooms_bp = Blueprint('rooms', __name__)

def generate_room_code():
    """Generate random 6-digit room code"""
    return ''.join(random.choices(string.digits, k=6))

@rooms_bp.route('/api/rooms/create', methods=['POST'])
def create_room():
    """Create a new room"""
    data = request.json
    player_name = data.get('player_name')
    max_players = data.get('max_players', 4)
    
    # Generate room code
    room_code = generate_room_code()
    
    # Get or create user (simplified - using session)
    # For production, use Supabase Auth
    user_id = session.get('user_id', str(uuid.uuid4()))
    session['user_id'] = user_id
    
    # Create room
    room_data = {
        'room_code': room_code,
        'host_id': user_id,
        'status': 'waiting',
        'max_players': max_players,
        'current_players': 1
    }
    
    result = supabase.table('rooms').insert(room_data).execute()
    room_id = result.data[0]['id']
    
    # Add host as player
    player_data = {
        'room_id': room_id,
        'user_id': user_id,
        'player_name': player_name,
        'is_ready': False,
        'score': 0
    }
    supabase.table('players').insert(player_data).execute()
    
    return jsonify({
        'success': True,
        'room_id': room_id,
        'room_code': room_code,
        'user_id': user_id
    })

@rooms_bp.route('/api/rooms/join', methods=['POST'])
def join_room():
    """Join existing room"""
    data = request.json
    room_code = data.get('room_code')
    player_name = data.get('player_name')
    
    # Find room
    room_result = supabase.table('rooms')\
        .select('*')\
        .eq('room_code', room_code)\
        .execute()
    
    if not room_result.data:
        return jsonify({'success': False, 'error': 'Room not found'}), 404
    
    room = room_result.data[0]
    
    if room['status'] != 'waiting':
        return jsonify({'success': False, 'error': 'Game already started'}), 400
    
    if room['current_players'] >= room['max_players']:
        return jsonify({'success': False, 'error': 'Room is full'}), 400
    
    # Add player
    user_id = session.get('user_id', str(uuid.uuid4()))
    session['user_id'] = user_id
    
    player_data = {
        'room_id': room['id'],
        'user_id': user_id,
        'player_name': player_name,
        'is_ready': False,
        'score': 0
    }
    
    supabase.table('players').insert(player_data).execute()
    
    # Update room player count
    supabase.table('rooms')\
        .update({'current_players': room['current_players'] + 1})\
        .eq('id', room['id'])\
        .execute()
    
    return jsonify({
        'success': True,
        'room_id': room['id'],
        'room_code': room_code,
        'user_id': user_id
    })

@rooms_bp.route('/api/rooms/<room_code>', methods=['GET'])
def get_room(room_code):
    """Get room details with players"""
    room_result = supabase.table('rooms')\
        .select('*, players(*)')\
        .eq('room_code', room_code)\
        .execute()
    
    if not room_result.data:
        return jsonify({'success': False, 'error': 'Room not found'}), 404
    
    return jsonify({
        'success': True,
        'room': room_result.data[0]
    })