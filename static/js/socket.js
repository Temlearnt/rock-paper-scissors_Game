// socket.js
const socket = io();

// ============ SOCKET STATE ============
let currentRoomCode = null;
let currentUserId = null;
let currentPlayerId = null;

// ============ SOCKET EVENTS ============
socket.on('connect', () => {
    console.log('🔌 Connected to server');
    showToast('Connected to server', 'success');
});

socket.on('disconnect', () => {
    console.log('🔌 Disconnected from server');
    showToast('Disconnected from server', 'error');
});

socket.on('player_joined', (data) => {
    console.log('👤 Player joined:', data);
    if (data.room) {
        updateRoomUI(data.room);
    }
});

socket.on('players_updated', (data) => {
    console.log('👥 Players updated:', data);
    if (data.room) {
        updateRoomUI(data.room);
    }
});

socket.on('game_started', (data) => {
    console.log('🎮 Game started:', data);
    showToast('Game started!', 'success');
    if (window.startGame) {
        window.startGame(data);
    }
});

socket.on('game_result', (data) => {
    console.log('🏆 Game result:', data);
    showResult(data.result);
});

// ============ SOCKET FUNCTIONS ============
function joinRoomSocket(roomCode, userId, playerId) {
    currentRoomCode = roomCode;
    currentUserId = userId;
    currentPlayerId = playerId;
    
    socket.emit('join_room', {
        room_code: roomCode,
        user_id: userId
    });
}

function emitPlayerReady(roomCode, userId, playerId) {
    socket.emit('player_ready', {
        room_code: roomCode,
        user_id: userId,
        player_id: playerId
    });
}

function emitMakeMove(roomCode, userId, roomId, choice) {
    socket.emit('make_move', {
        room_code: roomCode,
        user_id: userId,
        room_id: roomId,
        choice: choice
    });
}

// ============ UPDATE FUNCTIONS ============
function updateRoomUI(room) {
    // Update players list
    const playersList = document.getElementById('playersList');
    if (playersList) {
        playersList.innerHTML = room.players.map(p => `
            <div class="flex items-center justify-between p-3 rounded-xl border border-[#e2e8f0] bg-brand-surface">
                <div class="flex items-center gap-2.5">
                    <div class="w-8 h-8 rounded-full bg-brand-ink text-white flex items-center justify-center font-bold text-xs">
                        ${p.player_name.charAt(0).toUpperCase()}
                    </div>
                    <span class="text-xs font-bold">${p.player_name}</span>
                </div>
                <span class="text-[10px] font-extrabold uppercase tracking-widest px-3 py-1 rounded-full ${p.is_ready ? 'bg-brand-success-tint text-brand-success' : 'bg-amber-50 text-amber-600'}">
                    ${p.is_ready ? 'Siap' : 'Menunggu'}
                </span>
            </div>
        `).join('');
    }
}

function showResult(result) {
    if (result.draw) {
        showToast('🤝 Seri!', 'info');
    } else {
        showToast(`🏆 ${result.winner} menang!`, 'success');
    }
}

// Export for global use
window.socket = socket;
window.joinRoomSocket = joinRoomSocket;
window.emitPlayerReady = emitPlayerReady;
window.emitMakeMove = emitMakeMove;
window.updateRoomUI = updateRoomUI;
window.showResult = showResult;