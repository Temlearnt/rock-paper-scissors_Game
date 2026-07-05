@leaderboard_bp.route('/api/leaderboard', methods=['GET'])
def get_leaderboard():
    """Get top 10 scores"""
    result = supabase.table('leaderboard')\
        .select('*')\
        .order('score', desc=True)\
        .limit(10)\
        .execute()
    
    return jsonify({
        'success': True,
        'data': result.data
    })