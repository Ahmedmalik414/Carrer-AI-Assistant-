from flask import Flask, request, jsonify, render_template, redirect, url_for, session, Response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from langgraph_logic import chatbot, retrieve_all_threads, delete_thread_db
from langchain_core.messages import HumanMessage
import uuid
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s %(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["SECRET_KEY"] = "super-secret-key"
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://career_user:03345265362@localhost/career_ai"
app.config["SENDFILE_ON"] = False
app.config["DEBUG"] = True

db = SQLAlchemy(app)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150))
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)

class Thread(db.Model):
    id = db.Column(db.String(255), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(255), default=None)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    user = db.relationship('User', backref=db.backref('threads', lazy=True))

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

def generate_thread_id(user_id):
    return f"{user_id}_{uuid.uuid4()}"

def get_default_state():
    """ Return a default MentorState dictionary with all fields initialized. """
    return {
        'name': '',
        'email': '',
        'age': '',
        'location': '',
        'educationLevel': '',
        'currentRole': '',
        'careerGoal': '',
        'industryInterests': [],
        'skillLevel': '',
        'toolsKnown': [],
        'certifications': [],
        'preferredLearningStyle': '',
        'learningResources': [],
        'topicsLearned': [],
        'pastProjects': [],
        'workExperience': '',
        'productivityTools': [],
        'weakAreas': [],
        'challengesFaced': [],
        'motivationLevel': '',
        'languagesSpoken': [],
        'additionalNotes': '',
        'messages': []
    }

def get_latest_user_state():
    """ Retrieve the most complete state for the current user from their threads.
    Returns a default state if no valid state is found. """
    try:
        threads = Thread.query.filter_by(user_id=current_user.id).order_by(Thread.created_at.desc()).all()
        if not threads:
            logger.debug("No threads found for user %s, returning default state", current_user.id)
            return get_default_state()

        required_fields = ['name', 'email', 'age', 'educationLevel', 'currentRole', 'careerGoal']
        best_state = None
        min_missing_fields = len(required_fields)

        for thread in threads:
            state = chatbot.get_state(config={'configurable': {'thread_id': thread.id}})
            if state and state.values:
                missing_fields = [f for f in required_fields if not state.values.get(f)]
                if len(missing_fields) < min_missing_fields:
                    min_missing_fields = len(missing_fields)
                    best_state = state.values
                    logger.debug("Found state for thread %s with %d missing fields", thread.id, len(missing_fields))
                if min_missing_fields == 0:
                    break

        if best_state:
            logger.debug("Returning best state for user %s: %s", current_user.id, best_state)
            return best_state

        logger.debug("No valid state found for user %s, returning default state", current_user.id)
        return get_default_state()
    except Exception as e:
        logger.error("Error retrieving latest user state: %s", str(e))
        return get_default_state()

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("chat"))
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        if not email or not password:
            return render_template("signup.html", error="Email and password required")
        if User.query.filter_by(email=email).first():
            return render_template("signup.html", error="Email already registered")
        hashed_pw = generate_password_hash(password, method="pbkdf2:sha256")
        user = User(username=username, email=email, password=hashed_pw)
        db.session.add(user)
        db.session.commit()
        login_user(user, remember=True)
        return redirect(url_for("chat"))
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("chat"))
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()
        if not user or not check_password_hash(user.password, password):
            return render_template("login.html", error="Invalid credentials")
        login_user(user, remember=True)
        return redirect(url_for("chat"))
    return render_template("login.html")

@app.route("/")
@login_required
def chat():
    try:
        if 'chat_threads' not in session:
            session['chat_threads'] = [thread.id for thread in Thread.query.filter_by(user_id=current_user.id).all()]
        thread_id = session.get('thread_id')
        if not thread_id or thread_id not in session['chat_threads']:
            thread_id = None
        session.modified = True
        logger.debug("Rendering chat page for user %s, thread_id: %s", current_user.id, thread_id)
        return render_template("chat.html", thread_id=thread_id)
    except Exception as e:
        logger.error("Error rendering chat page: %s", str(e))
        return jsonify({"status": "error", "message": f"Failed to load chat: {str(e)}"}), 500

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

@app.route("/get_threads", methods=["GET"])
@login_required
def get_threads():
    try:
        user_id = str(current_user.id)
        threads = Thread.query.filter_by(user_id=user_id).order_by(Thread.created_at.desc()).all()
        thread_data = [{'id': thread.id, 'name': thread.name} for thread in threads]
        logger.debug("Fetched threads for user %s: %s", user_id, thread_data)
        return jsonify(thread_data)
    except Exception as e:
        logger.error("Error fetching threads: %s", str(e))
        return jsonify({"status": "error", "message": f"Failed to fetch threads: {str(e)}"}), 500

@app.route("/new_chat", methods=["POST"])
@login_required
def new_chat():
    try:
        thread_id = generate_thread_id(current_user.id)
        session['thread_id'] = thread_id
        if 'chat_threads' not in session:
            session['chat_threads'] = []
        if thread_id not in session['chat_threads']:
            session['chat_threads'].append(thread_id)
        default_name = f"Conversation {thread_id.split('_')[1][:8]}"
        thread = Thread(id=thread_id, user_id=current_user.id, name=default_name)
        db.session.add(thread)
        db.session.commit()

        # Get the most complete state
        latest_state = get_latest_user_state()
        initial_state = get_default_state()

        # Deduplicate list fields when merging
        list_fields = [
            'industryInterests', 'toolsKnown', 'certifications', 'learningResources',
            'topicsLearned', 'pastProjects', 'productivityTools', 'weakAreas',
            'challengesFaced', 'languagesSpoken'
        ]
        for field in latest_state:
            if field != 'messages':
                initial_state[field] = latest_state[field]
        initial_state['messages'] = []

        chatbot.update_state(
            config={'configurable': {'thread_id': thread_id}},
            values=initial_state
        )
        session.modified = True
        logger.debug("Created new thread %s for user %s with state: %s", thread_id, current_user.id, {k: v for k, v in initial_state.items() if k != 'messages'})
        return jsonify({'thread_id': thread_id})
    except Exception as e:
        logger.error("Error creating new chat: %s", str(e))
        db.session.rollback()
        return jsonify({"status": "error", "message": f"Failed to create new chat: {str(e)}"}), 500

@app.route("/rename_thread/<thread_id>", methods=["POST"])
@login_required
def rename_thread(thread_id):
    try:
        data = request.get_json()
        new_name = data.get('new_name')
        if not new_name or new_name.strip() == '':
            return jsonify({"status": "error", "message": "No new name provided"}), 400
        thread = Thread.query.filter_by(id=thread_id, user_id=current_user.id).first()
        if not thread:
            return jsonify({"status": "error", "message": "Thread not found or not authorized"}), 404
        thread.name = new_name.strip()
        db.session.commit()
        logger.debug("Renamed thread %s to %s", thread_id, new_name)
        return jsonify({"status": "success"})
    except Exception as e:
        logger.error("Error renaming thread %s: %s", thread_id, str(e))
        return jsonify({"status": "error", "message": f"Failed to rename thread: {str(e)}"}), 500

@app.route("/delete_thread/<thread_id>", methods=["POST"])
@login_required
def delete_thread(thread_id):
    try:
        if 'chat_threads' in session and thread_id in session['chat_threads']:
            session['chat_threads'].remove(thread_id)
            session.modified = True
        thread = Thread.query.filter_by(id=thread_id, user_id=current_user.id).first()
        if thread:
            db.session.delete(thread)
            db.session.commit()
        if delete_thread_db(thread_id):
            logger.debug("Deleted thread %s", thread_id)
            return jsonify({"status": "success"})
        return jsonify({"status": "error", "message": "Failed to delete thread from database"}), 500
    except Exception as e:
        db.session.rollback()
        logger.error("Error deleting thread %s: %s", thread_id, str(e))
        return jsonify({"status": "error", "message": f"Server error: {str(e)}"}), 500

@app.route("/load_conversation/<thread_id>", methods=["GET"])
@login_required
def load_conversation(thread_id):
    try:
        state = chatbot.get_state(config={'configurable': {'thread_id': thread_id}})
        messages = state.values.get('messages', []) if state else []
        formatted_messages = [
            {'role': 'user' if isinstance(msg, HumanMessage) else 'bot', 'content': msg.content}
            for msg in messages
        ]
        logger.debug("Loaded conversation for thread %s: %s messages", thread_id, len(formatted_messages))
        return jsonify(formatted_messages)
    except Exception as e:
        logger.error("Error loading conversation for thread %s: %s", thread_id, str(e))
        return jsonify({"status": "error", "message": f"Failed to load conversation: {str(e)}"}), 500

@app.route("/chat", methods=["POST"])
@login_required
def handle_chat():
    try:
        data = request.get_json()
        user_input = data.get('message')
        thread_id = data.get('thread_id')
        if not user_input or not thread_id:
            return jsonify({"status": "error", "message": "Missing message or thread_id"}), 400

        def generate():
            try:
                current_state = chatbot.get_state(config={'configurable': {'thread_id': thread_id}})
                current_state_values = current_state.values if current_state else get_default_state()
                if 'messages' not in current_state_values:
                    current_state_values['messages'] = []
                current_state_values['messages'].append(HumanMessage(content=user_input))
                for message_chunk, metadata in chatbot.stream(
                    current_state_values,
                    config={'configurable': {'thread_id': thread_id}},
                    stream_mode='messages'
                ):
                    yield message_chunk.content.encode('utf-8')
            except Exception as e:
                logger.error("Error streaming chat response for thread %s: %s", thread_id, str(e))
                yield f"Error: {str(e)}".encode('utf-8')

        logger.debug("Handling chat request for thread %s, message: %s", thread_id, user_input)
        return Response(generate(), content_type='text/plain; charset=utf-8')
    except Exception as e:
        logger.error("Error in /chat endpoint: %s", str(e))
        return jsonify({"status": "error", "message": f"Failed to process chat: {str(e)}"}), 500

@app.route("/user_form")
@login_required
def user_form():
    try:
        logger.debug("Rendering user_form for user %s", current_user.id)
        return render_template("user_form.html")
    except Exception as e:
        logger.error("Error rendering user_form: %s", str(e))
        return jsonify({"status": "error", "message": f"Failed to load form: {str(e)}"}), 500

@app.route("/get_user_data")
@login_required
def get_user_data():
    try:
        state = get_latest_user_state()
        user_data = {k: v for k, v in state.items() if k != 'messages'}
        logger.debug("Fetched user data for user %s: %s", current_user.id, user_data)
        return jsonify(user_data)
    except Exception as e:
        logger.error("Error fetching user data: %s", str(e))
        return jsonify({"status": "error", "message": f"Failed to fetch user data: {str(e)}"}), 500

@app.route("/user_form.json")
@login_required
def get_user_form_data():
    try:
        state = get_latest_user_state()
        user_data = {k: v for k, v in state.items() if k != 'messages'}
        logger.debug("Fetched user form data for user %s: %s", current_user.id, user_data)
        return jsonify(user_data)
    except Exception as e:
        logger.error("Error fetching user form data: %s", str(e))
        return jsonify({"status": "error", "message": f"Failed to fetch form data: {str(e)}"}), 500

@app.route("/submit", methods=["POST"])
@login_required
def submit():
    try:
        data = request.get_json()
        if not data:
            logger.warning("No data provided in /submit")
            return jsonify({"status": "error", "message": "No data provided"}), 400

        required_fields = [
            'name', 'email', 'age', 'educationLevel', 'currentRole', 'careerGoal',
            'industryInterests', 'skillLevel', 'toolsKnown', 'certifications',
            'topicsLearned', 'pastProjects', 'workExperience', 'productivityTools',
            'weakAreas', 'challengesFaced', 'motivationLevel', 'languagesSpoken'
        ]
        missing_fields = [field for field in required_fields if not data.get(field) or (isinstance(data.get(field), list) and not data.get(field))]
        if missing_fields:
            logger.warning("Missing required fields in /submit: %s", missing_fields)
            return jsonify({"status": "error", "message": f"Please fill all required fields: {', '.join(missing_fields)}"}), 400

        latest_state = get_latest_user_state()
        updated_state = latest_state.copy()
        for field in required_fields:
            default_value = '' if isinstance(updated_state.get(field), str) else []
            updated_state[field] = data.get(field, updated_state.get(field, default_value))
        if 'additionalNotes' in data:
            updated_state['additionalNotes'] = data['additionalNotes']

        threads = Thread.query.filter_by(user_id=current_user.id).all()
        for thread in threads:
            try:
                thread_state = chatbot.get_state(config={'configurable': {'thread_id': thread.id}})
                thread_state_values = thread_state.values if thread_state else get_default_state()
                thread_state_values.update({k: v for k, v in updated_state.items() if k != 'messages'})
                chatbot.update_state(
                    values=thread_state_values,
                    config={'configurable': {'thread_id': thread.id}}
                )
            except Exception as e:
                logger.error("Error updating state for thread %s: %s", thread.id, str(e))
                continue  # Continue with other threads instead of crashing

        logger.debug("Successfully updated state for user %s: %s", current_user.id, {k: v for k, v in updated_state.items() if k != 'messages'})
        return jsonify({"status": "success", "data": {k: v for k, v in updated_state.items() if k != 'messages'}})
    except Exception as e:
        logger.error("Error in /submit endpoint: %s", str(e))
        return jsonify({"status": "error", "message": f"Failed to submit form: {str(e)}"}), 500

@app.route("/latest_state", methods=["GET"])
@login_required
def get_latest_state_endpoint():
    try:
        state = get_latest_user_state()
        logger.debug("Fetched latest state for user %s: %s", current_user.id, state)
        return jsonify({"status": "success", "state": state})
    except Exception as e:
        logger.error("Error fetching latest state: %s", str(e))
        return jsonify({"status": "error", "message": f"Failed to fetch state: {str(e)}"}), 500

if __name__ == "__main__":
    try:
        with app.app_context():
            db.create_all()
        logger.info("Starting Flask server")
        app.run(debug=True)
    except Exception as e:
        logger.error("Error starting Flask server: %s", str(e))