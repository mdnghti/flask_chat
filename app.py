from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_socketio import SocketIO, join_room, leave_room, send, emit
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from config import Config
from models import db, User, Room
import datetime
import os
import random

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
socketio = SocketIO(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def get_user_color():
    if 'color' not in session:
        session['color'] = "#{:06x}".format(random.randint(0, 0xFFFFFF))
    return session['color']

def log_message_to_file(room_name, username, message):
    log_dir = 'logs'
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    filename = os.path.join(log_dir, f"{room_name}.log")
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    with open(filename, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {username}: {message}\n")


@app.route('/', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('chat'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user is None:
            if not password:
                flash('You must enter the pass!')
                return render_template('login.html', ask_pass=True, username=username)
            
            new_user = User(username=username)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()
            login_user(new_user)
            return redirect(url_for('chat'))
        
        else:
            if user.check_password(password):
                login_user(user)
                return redirect(url_for('chat'))
            else:
                flash('Invlid pass')
                return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    logout_user()
    session.pop('color', None)
    return redirect(url_for('login'))


@app.route('/chat')
@login_required
def chat():
    my_rooms = current_user.rooms
    return render_template('chat.html', username=current_user.username, rooms=my_rooms)


@socketio.on('create_room')
def handle_create_room(data):
    room_name = data['room_name']
    if Room.query.filter_by(name=room_name).first():
        emit('error', {'msg': 'A room with this name is currently exist'})
    else:
        new_room = Room(name=room_name, owner_id=current_user.id)
        new_room.members.append(current_user)
        db.session.add(new_room)
        db.session.commit()
        emit('room_created', {'room_name': room_name})


@socketio.on('invite_user')
def handle_invite(data):
    target_username = data['username']
    room_name = data['room_name']
    
    room = Room.query.filter_by(name=room_name).first()
    target_user = User.query.filter_by(username=target_username).first()
    
    if not room or not target_user:
        emit('error', {'msg': 'There is no room or user with this name'})
        return

    if room.owner_id != current_user.id:
        emit('error', {'msg': 'Only a room owner can invite others'})
        return

    if target_user not in room.members:
        room.members.append(target_user)
        db.session.commit()
        emit('invitation_success', {'msg': f'User {target_username} is added in {room_name}'})
    else:
        emit('error', {'msg': 'This user is already added'})


@socketio.on('join')
def on_join(data):
    room_name = data['room']
    room = Room.query.filter_by(name=room_name).first()

    if room and (current_user in room.members):
        join_room(room_name)
        color = get_user_color()
        msg = f"{current_user.username} entered in room."
        
        log_message_to_file(room_name, "SYSTEM", msg)
        
        emit('message', {'username': 'System', 'msg': msg, 'color': '#000000'}, room=room_name)
    else:
        emit('error', {'msg': 'You do not have access to this room'})


@socketio.on('leave')
def on_leave(data):
    room_name = data['room']
    leave_room(room_name)
    msg = f"{current_user.username} left the room."
    
    log_message_to_file(room_name, "SYSTEM", msg)
    
    emit('message', {'username': 'System', 'msg': msg, 'color': '#000000'}, room=room_name)


@socketio.on('text_message')
def handle_message(data):
    room_name = data['room']
    msg = data['msg']
    color = get_user_color()
    
    log_message_to_file(room_name, current_user.username, msg)
    
    emit('message', {'username': current_user.username, 'msg': msg, 'color': color}, room=room_name)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    socketio.run(app, debug=True, port=8080)