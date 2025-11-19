from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask import flash, get_flashed_messages
from datetime import datetime, date, timedelta
from calendar import monthrange
import json

app = Flask(__name__)
app.secret_key = 'admin123'

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///academia.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login_admin'

HOLIDAYS_PATH = 'config/holidays.json'

def load_holidays():
    try:
        with open(HOLIDAYS_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return set(str(x) for x in data)
    except Exception:
        return set()

def is_holiday(d: date) -> bool:
    return d.isoformat() in load_holidays()

WEEKDAY_IDX = {'Segunda':0, 'Terça':1, 'Quarta':2, 'Quinta':3, 'Sexta':4, 'Sábado':5, 'Domingo':6}
WEEKDAY_ABBR = {'Segunda':'Seg', 'Terça':'Ter', 'Quarta':'Qua', 'Quinta':'Qui', 'Sexta':'Sex', 'Sábado':'Sáb', 'Domingo':'Dom'}
MONTH_ABBR_PT = ['Jan','Fev','Mar','Abr','Mai','Jun','Jul','Ago','Set','Out','Nov','Dez']

def date_for_weekday_pt(dia_semana_pt: str, base: date | None = None) -> date:
    """Retorna a data (dentro desta semana) correspondente ao dia_semana_pt."""
    base = base or date.today()
    target = WEEKDAY_IDX[dia_semana_pt]
    delta = (target - base.weekday()) % 7
    return base + timedelta(days=delta)

def label_semana_dia(dia_semana_pt: str, base: date | None = None) -> str:
    """Formata 'Seg 03 Nov' para o dia informado, relativo à semana do 'base' (hoje por padrão)."""
    d = date_for_weekday_pt(dia_semana_pt, base)
    abbr_w = WEEKDAY_ABBR[dia_semana_pt]
    abbr_m = MONTH_ABBR_PT[d.month - 1]
    return f"{abbr_w} {d.strftime('%d')} {abbr_m}"

CANCELAMENTOS_PATH = 'config/cancelamentos.json'

def load_cancelamentos():
    try:
        with open(CANCELAMENTOS_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}

def save_cancelamentos(data):
    with open(CANCELAMENTOS_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

CUTOFF_HOUR = 14

AVISOS_PATH = 'config/avisos.json'

def load_avisos():
    try:
        import json, os
        if not os.path.exists(AVISOS_PATH):
            return []
        with open(AVISOS_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        # valida estrutura básica
        avisos = []
        for item in data:
            avisos.append({
                "title": item.get("title", "Aviso"),
                "body": item.get("body", ""),
                "variant": item.get("variant", "dark"),      # dark | light
                "accent": item.get("accent", "warning"),     # warning | primary | success...
                "icon": item.get("icon", "📢"),
                "interval": int(item.get("interval", 6000)), # ms por slide
            })
        return avisos
    except Exception:
        return []

FAIXAS_ORDER = [
    "Branca",
    "Amarela",
    "Laranja",
    "Jade",
    "Verde",
    "Roxa",
    "Vermelha",
    "Marrom Claro",
    "Marrom Escuro",
    "Preta",
    "Preta 1 Grau",
    "Preta 2 Grau",
    "Preta 3 Grau",
    "Preta 4 Grau",
    "Preta 5 Grau",
]

class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)

    def __repr__(self):
        return f'<Usuario {self.nome}>'

class Aluno(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    numero_matricula = db.Column(db.String(10), unique=True, nullable=False)
    numero_aluno     = db.Column(db.String(10), unique=True, nullable=False)
    nome             = db.Column(db.String(100), nullable=False)
    idade        = db.Column(db.Integer, nullable=True)
    endereco     = db.Column(db.String(150), nullable=True)
    bairro       = db.Column(db.String(100), nullable=True)
    cidade       = db.Column(db.String(100), nullable=True)
    estado       = db.Column(db.String(2),   nullable=True)
    cep          = db.Column(db.String(10),  nullable=True)
    nacionalidade = db.Column(db.String(50), nullable=True)
    data_nascimento = db.Column(db.String(10), nullable=False)
    cpf             = db.Column(db.String(14), nullable=False)
    rg           = db.Column(db.String(20),  nullable=True)
    estado_civil = db.Column(db.String(20),  nullable=True)
    nome_conjuge = db.Column(db.String(100), nullable=True)
    sexo         = db.Column(db.String(1),   nullable=True)
    telefone = db.Column(db.String(20),  nullable=False)
    email    = db.Column(db.String(120), nullable=False)
    nome_pai = db.Column(db.String(100), nullable=True)
    nome_mae = db.Column(db.String(100), nullable=True)
    faixa = db.Column(db.String(20), nullable=False)
    codigo_acesso_hash = db.Column(db.String(128), nullable=False)

    def __repr__(self):
        return f'<Aluno {self.nome}>'

    def set_codigo_acesso(self, codigo: str):
        self.codigo_acesso_hash = generate_password_hash(codigo)

    def verificar_codigo_acesso(self, codigo: str) -> bool:
        if not self.codigo_acesso_hash:
            return False
        return check_password_hash(self.codigo_acesso_hash, codigo)

class Admin(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False, unique=True)
    senha_hash = db.Column(db.String(128), nullable=False)

    def set_senha(self, senha):
        self.senha_hash = generate_password_hash(senha)

    def verificar_senha(self, senha):
        return check_password_hash(self.senha_hash, senha)

class Horario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    dia_semana = db.Column(db.String(20), nullable=False)
    hora = db.Column(db.String(5), nullable=False)
    faixa = db.Column(db.String(20), nullable=False)

    def __repr__(self):
        return f"<Horario {self.dia_semana} {self.hora} - {self.faixa}>"

class Agendamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    aluno_id = db.Column(db.Integer, db.ForeignKey('aluno.id'), nullable=False)
    horario_id = db.Column(db.Integer, db.ForeignKey('horario.id'), nullable=False)

    aluno = db.relationship('Aluno', backref='agendamentos')
    horario = db.relationship('Horario', backref='agendamentos')


@login_manager.user_loader
def load_user(admin_id):
    return Admin.query.get(int(admin_id))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/acessar_aluno', methods=['GET', 'POST'])
def acessar_aluno():
    aluno = None

    aluno_id = request.args.get('aluno_id', type=int)
    if aluno_id:
        aluno = Aluno.query.get(aluno_id)

    if request.method == 'POST':
        matricula = request.form['matricula']
        senha = request.form['senha']
        aluno = Aluno.query.filter_by(numero_matricula=matricula).first()
        if aluno and aluno.verificar_codigo_acesso(senha):
            return render_template('acessar_aluno.html', aluno=aluno,
                                   CUTOFF_HOUR=CUTOFF_HOUR, NOW_HOUR=datetime.now().hour)
        flash('Matrícula ou código de acesso inválidos!', 'danger')

    return render_template('acessar_aluno.html', aluno=aluno,
                           CUTOFF_HOUR=CUTOFF_HOUR, NOW_HOUR=datetime.now().hour)


@app.route('/login_admin', methods=['GET', 'POST'])
def login_admin():
    if request.method == 'POST':
        email = request.form['email']
        senha = request.form['senha']

        admin = Admin.query.filter_by(email=email).first()
        if admin and admin.verificar_senha(senha):
            login_user(admin)
            return redirect(url_for('admin_painel'))
        else:
            flash('Email ou senha incorretos!', 'danger')

    return render_template('login_admin.html')

@app.route('/login_aluno', methods=['GET', 'POST'])
def login_aluno():
    if request.method == 'POST':
        matricula = request.form['matricula']
        senha = request.form['senha']

        aluno = Aluno.query.filter_by(numero_matricula=matricula).first()

        if aluno and aluno.verificar_codigo_acesso(senha):
            faixa = aluno.faixa
            horarios = Horario.query.filter_by(faixa=faixa).all()
            hoje = datetime.now()
            weekday_map = {
                0: 'Segunda', 1: 'Terça', 2: 'Quarta',
                3: 'Quinta', 4: 'Sexta', 5: 'Sábado', 6: 'Domingo'
            }
            dia_hoje = weekday_map[hoje.weekday()]
            dia_disponivel = None

            # Domingo ou feriado: sem agendamento
            if dia_hoje == 'Domingo' or is_holiday(hoje.date()):
                dia_disponivel = None
            # Segunda a Quinta: pode agendar no mesmo dia até 14h
            elif dia_hoje in ['Segunda','Terça','Quarta','Quinta']:
                if hoje.hour < CUTOFF_HOUR:
                    dia_disponivel = dia_hoje
            # Sexta: pode agendar no mesmo dia até 14h OU agendar sábado entre 16h-20h
            elif dia_hoje == 'Sexta':
                if hoje.hour < CUTOFF_HOUR:
                    dia_disponivel = 'Sexta'
                elif 16 <= hoje.hour < 20:
                    dia_disponivel = 'Sábado'
            # Sábado: pode agendar no mesmo dia até 14h
            elif dia_hoje == 'Sábado':
                if hoje.hour < CUTOFF_HOUR:
                    dia_disponivel = 'Sábado'

            if not dia_disponivel:
                if dia_hoje == 'Domingo':
                    msg = 'Agendamentos não são permitidos aos domingos.'
                elif is_holiday(hoje.date()):
                    msg = 'Hoje é feriado. Agendamentos não são permitidos em feriados.'
                elif dia_hoje == 'Sexta' and hoje.hour >= CUTOFF_HOUR and hoje.hour < 16:
                    msg = f'Para agendar aulas de sexta, faça o agendamento até as {CUTOFF_HOUR}h. Para agendar aulas de sábado, aguarde até às 16h.'
                elif dia_hoje == 'Sexta' and hoje.hour >= 20:
                    msg = 'O horário para agendamento de sábado encerrou (disponível sexta das 16h às 20h).'
                elif dia_hoje in ['Segunda','Terça','Quarta','Quinta'] and hoje.hour >= CUTOFF_HOUR:
                    msg = f'O horário para agendamento de hoje encerrou às {CUTOFF_HOUR}h.'
                elif dia_hoje == 'Sábado' and hoje.hour >= CUTOFF_HOUR:
                    msg = f'O horário para agendamento de hoje encerrou às {CUTOFF_HOUR}h.'
                else:
                    msg = 'Hoje não há disponibilidade para agendamento.'
                flash(msg, 'warning')
                return render_template('horarios_aluno.html',
                                       aluno=aluno,
                                       horarios=[],
                                       CUTOFF_HOUR=CUTOFF_HOUR,
                                       DIA_DISPONIVEL=None)

            horarios = Horario.query.filter_by(faixa=faixa, dia_semana=dia_disponivel).all()

            return render_template(
                'horarios_aluno.html',  
                aluno=aluno,
                horarios=horarios,
                CUTOFF_HOUR=CUTOFF_HOUR,
                NOW_HOUR=hoje.hour,
                DIA_DISPONIVEL=dia_disponivel,
                DIA_LABEL=label_semana_dia(dia_disponivel, hoje.date())
)

        else:
            flash('Matrícula ou senha inválidos!', 'danger')

    return render_template('login_aluno.html')

@app.route('/cadastro_admin', methods=['GET', 'POST'])
def cadastro_admin():
    if request.method == 'POST':
        email = request.form['email']
        senha = request.form['senha']

        novo_admin = Admin(email=email)
        novo_admin.set_senha(senha)

        db.session.add(novo_admin)
        db.session.commit()

        flash('Administrador cadastrado com sucesso!', 'success')
        return redirect(url_for('login_admin'))

    return render_template('cadastro_admin.html')

horarios_validos = {
    'Segunda':   ['08:30', '09:30', '16:00', '17:00', '18:00', '19:00', '20:00', '21:00'],
    'Terça':     ['09:30', '16:00', '17:00', '18:00', '19:00', '20:00', '21:00'],
    'Quarta':    ['09:30', '16:00', '17:00', '18:00', '19:00', '20:00', '21:00'],
    'Quinta':    ['08:30', '09:30', '16:00', '17:00', '18:00', '19:00', '20:00'],
    'Sexta':     ['09:30', '17:00', '18:00', '19:00'],
    'Sábado':    ['09:00', '10:00', '11:00', '12:00']
}

@app.route('/cadastrar_horario', methods=['GET', 'POST'])
def cadastrar_horario():
    if request.method == 'GET':
        aluno_id = request.args.get('aluno_id', type=int)
        if not aluno_id:
            flash('Aluno não identificado.', 'warning')
            return redirect(url_for('acessar_aluno'))

        aluno = Aluno.query.get_or_404(aluno_id)

        hoje = datetime.now()
        weekday_map = {
            0: 'Segunda', 1: 'Terça', 2: 'Quarta',
            3: 'Quinta', 4: 'Sexta', 5: 'Sábado', 6: 'Domingo'
        }
        dia_hoje = weekday_map[hoje.weekday()]
        dia_disponivel = None

        # Domingo ou feriado: sem agendamento
        if dia_hoje == 'Domingo' or is_holiday(hoje.date()):
            dia_disponivel = None
        # Segunda a Quinta: pode agendar no mesmo dia até 14h
        elif dia_hoje in ['Segunda','Terça','Quarta','Quinta']:
            if hoje.hour < CUTOFF_HOUR:
                dia_disponivel = dia_hoje
        # Sexta: pode agendar no mesmo dia até 14h OU agendar sábado entre 16h-20h
        elif dia_hoje == 'Sexta':
            if hoje.hour < CUTOFF_HOUR:
                dia_disponivel = 'Sexta'
            elif 16 <= hoje.hour < 20:
                dia_disponivel = 'Sábado'
        # Sábado: pode agendar no mesmo dia até 14h
        elif dia_hoje == 'Sábado':
            if hoje.hour < CUTOFF_HOUR:
                dia_disponivel = 'Sábado'

        if not dia_disponivel:
            if dia_hoje == 'Domingo':
                msg = 'Agendamentos não são permitidos aos domingos.'
            elif is_holiday(hoje.date()):
                msg = 'Hoje é feriado. Agendamentos não são permitidos em feriados.'
            elif dia_hoje == 'Sexta' and hoje.hour >= CUTOFF_HOUR and hoje.hour < 16:
                msg = f'Para agendar aulas de sexta, faça o agendamento até as {CUTOFF_HOUR}h. Para agendar aulas de sábado, aguarde até às 16h.'
            elif dia_hoje == 'Sexta' and hoje.hour >= 20:
                msg = 'O horário para agendamento de sábado encerrou (disponível sexta das 16h às 20h).'
            elif dia_hoje in ['Segunda','Terça','Quarta','Quinta'] and hoje.hour >= CUTOFF_HOUR:
                msg = f'O horário para agendamento de hoje encerrou às {CUTOFF_HOUR}h.'
            elif dia_hoje == 'Sábado' and hoje.hour >= CUTOFF_HOUR:
                msg = f'O horário para agendamento de hoje encerrou às {CUTOFF_HOUR}h.'
            else:
                msg = 'Hoje não há disponibilidade para agendamento.'
            flash(msg, 'warning')
            return redirect(url_for('acessar_aluno', aluno_id=aluno.id))

        horarios = Horario.query.filter_by(faixa=aluno.faixa, dia_semana=dia_disponivel).all()

        bloqueios = load_cancelamentos()
        data_hoje_str = datetime.now().date().isoformat()
        if data_hoje_str in bloqueios:
            horarios_liberados = bloqueios[data_hoje_str]
            horarios = [h for h in horarios if h.hora in horarios_liberados]

        # Verificar se o aluno já tem agendamento neste dia
        agendamentos_existentes = Agendamento.query.filter_by(aluno_id=aluno.id).all()
        tem_agendamento_hoje = any(
            ag.horario.dia_semana == dia_disponivel 
            for ag in agendamentos_existentes
        )

        return render_template(
            'cadastrar_horario.html',
            aluno=aluno,
            horarios=horarios,
            DIA_DISPONIVEL=dia_disponivel,
            DIA_LABEL=label_semana_dia(dia_disponivel, hoje.date()),
            CUTOFF_HOUR=CUTOFF_HOUR,
            NOW_HOUR=hoje.hour,
            tem_agendamento_hoje=tem_agendamento_hoje
        )

    elif request.method == 'POST':
        aluno_id = request.form.get('aluno_id')
        dia_semana = request.form.get('dia_semana')
        hora = request.form.get('hora')
        faixa = request.form.get('faixa')

        if not aluno_id:
            flash('Aluno não identificado!', 'danger')
            return redirect(url_for('acessar_aluno'))

        if not dia_semana or not hora or not faixa:
            flash('Preencha todos os campos para continuar o agendamento.', 'warning')
            return redirect(url_for('cadastrar_horario', aluno_id=aluno_id))

        hoje = datetime.now()
        weekday_map = {
            'Monday': 'Segunda', 'Tuesday': 'Terça', 'Wednesday': 'Quarta',
            'Thursday': 'Quinta', 'Friday': 'Sexta', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
        }
        dia_atual_port = weekday_map[hoje.strftime('%A')]

        if dia_semana == dia_atual_port and hoje.hour >= CUTOFF_HOUR:
            flash(f'Regra de agendamento: para aulas no mesmo dia (segunda a sexta), o agendamento deve ser feito até as {CUTOFF_HOUR}h.', 'danger')
            return redirect(url_for('meus_agendamentos', aluno_id=aluno_id))

        horario = Horario.query.filter_by(dia_semana=dia_semana, hora=hora, faixa=faixa).first()
        if not horario:
            horario = Horario(dia_semana=dia_semana, hora=hora, faixa=faixa)
            db.session.add(horario)
            db.session.commit()

        ja_existe = Agendamento.query.filter_by(aluno_id=aluno_id, horario_id=horario.id).first()
        if ja_existe:
            flash('Você já possui um agendamento nesse horário!', 'warning')
            return redirect(url_for('meus_agendamentos', aluno_id=aluno_id))

        # Verificar se o aluno já tem outro agendamento no mesmo dia
        agendamentos_dia = Agendamento.query.filter_by(aluno_id=aluno_id).all()
        tem_agendamento_mesmo_dia = any(
            ag.horario.dia_semana == dia_semana 
            for ag in agendamentos_dia
        )
        if tem_agendamento_mesmo_dia:
            flash('Você já possui um agendamento neste dia! Não é permitido agendar mais de uma aula no mesmo dia.', 'danger')
            return redirect(url_for('meus_agendamentos', aluno_id=aluno_id))

        agendamento = Agendamento(aluno_id=aluno_id, horario_id=horario.id)
        db.session.add(agendamento)
        db.session.commit()

        flash('Horário cadastrado com sucesso!', 'success')
        return redirect(url_for('meus_agendamentos', aluno_id=aluno_id))

@app.route('/meus_agendamentos/<int:aluno_id>')
def meus_agendamentos(aluno_id):
    aluno = Aluno.query.get_or_404(aluno_id)
    agendamentos = Agendamento.query.filter_by(aluno_id=aluno.id).all()
    return render_template(
        'meus_agendamentos.html',
        aluno=aluno,
        agendamentos=agendamentos,
        CUTOFF_HOUR=CUTOFF_HOUR,
        NOW_HOUR=datetime.now().hour
    )

@app.route('/excluir_agendamento/<int:agendamento_id>')
def excluir_agendamento(agendamento_id):
    ag = Agendamento.query.get_or_404(agendamento_id)
    aluno_id = ag.aluno_id

    hoje = datetime.now()
    weekday_map = {0:'Segunda',1:'Terça',2:'Quarta',3:'Quinta',4:'Sexta',5:'Sábado',6:'Domingo'}
    hoje_nome = weekday_map[hoje.weekday()]
    if ag.horario.dia_semana == hoje_nome and hoje.hour >= CUTOFF_HOUR:
        flash(f'Você só pode excluir aulas do mesmo dia até as {CUTOFF_HOUR}:00.', 'danger')
        return redirect(url_for('meus_agendamentos', aluno_id=aluno_id))

    db.session.delete(ag)
    db.session.commit()
    flash('Agendamento excluído com sucesso!', 'success')
    return redirect(url_for('meus_agendamentos', aluno_id=aluno_id))


@app.route('/editar_agendamento/<int:agendamento_id>', methods=['GET','POST'])
def editar_agendamento(agendamento_id):
    ag = Agendamento.query.get_or_404(agendamento_id)
    aluno = Aluno.query.get_or_404(ag.aluno_id)

    hoje = datetime.now()
    weekday_map = {0:'Segunda',1:'Terça',2:'Quarta',3:'Quinta',4:'Sexta',5:'Sábado',6:'Domingo'}
    hoje_nome = weekday_map[hoje.weekday()]

    if ag.horario.dia_semana == hoje_nome and hoje.hour >= CUTOFF_HOUR:
        flash(f'Edição bloqueada: aulas do mesmo dia só podem ser alteradas até as {CUTOFF_HOUR}:00.', 'danger')
        return redirect(url_for('meus_agendamentos', aluno_id=aluno.id))

    if request.method == 'POST':
        novo_horario_id = request.form.get('horario_id', type=int)
        novo = Horario.query.get_or_404(novo_horario_id)

        if novo.dia_semana == hoje_nome and hoje.hour >= CUTOFF_HOUR:
            flash(f'Edição bloqueada para hoje após {CUTOFF_HOUR}:00.', 'danger')
            return redirect(url_for('meus_agendamentos', aluno_id=aluno.id))

        existe = Agendamento.query.filter_by(aluno_id=aluno.id, horario_id=novo.id).first()
        if existe:
            flash('Você já possui um agendamento nesse horário.', 'warning')
            return redirect(url_for('meus_agendamentos', aluno_id=aluno.id))

        ag.horario_id = novo.id
        db.session.commit()
        flash('Agendamento atualizado com sucesso!', 'success')
        return redirect(url_for('meus_agendamentos', aluno_id=aluno.id))

    horarios_opcoes = Horario.query.filter_by(
        dia_semana=ag.horario.dia_semana,
        faixa=ag.horario.faixa
    ).order_by(Horario.hora).all()

    return render_template(
        'editar_agendamento.html',
        aluno=aluno,
        agendamento=ag,
        horarios_opcoes=horarios_opcoes,
        CUTOFF_HOUR=CUTOFF_HOUR,
        NOW_HOUR=datetime.now().hour
    )

@app.route('/admin_painel')
@login_required
def admin_painel():
    return render_template('admin_painel.html')

@app.route('/novo_aluno', methods=['GET', 'POST'])
@login_required
def novo_aluno():
    if request.method == 'POST':
        numero_aluno = request.form['numero_aluno']

        codigo_acesso = request.form.get('codigo_acesso', '').strip()
        if not codigo_acesso:
            flash('Informe o código de acesso do aluno.', 'warning')
            return render_template('novo_aluno.html')

        ultimo_aluno = Aluno.query.order_by(Aluno.id.desc()).first()
        if ultimo_aluno and ultimo_aluno.numero_matricula.isdigit():
            nova_matricula = str(int(ultimo_aluno.numero_matricula) + 1).zfill(3)
        else:
            nova_matricula = "001"

        aluno = Aluno(
            numero_matricula=nova_matricula,
            numero_aluno=numero_aluno,
            nome=request.form['nome'],

            idade=int(request.form['idade']) if request.form.get('idade') else None,
            endereco=request.form.get('endereco') or None,
            bairro=request.form.get('bairro') or None,
            cidade=request.form.get('cidade') or None,
            estado=request.form.get('estado') or None,
            cep=request.form.get('cep') or None,
            nacionalidade=request.form.get('nacionalidade') or None,

            data_nascimento=request.form['data_nascimento'],
            cpf=request.form['cpf'],
            rg=request.form.get('rg') or None,
            estado_civil=request.form.get('estado_civil') or None,
            nome_conjuge=request.form.get('nome_conjuge') or None,
            sexo=request.form.get('sexo') or None,

            telefone=request.form['telefone'],
            email=request.form['email'],

            nome_pai=request.form.get('nome_pai') or None,
            nome_mae=request.form.get('nome_mae') or None,
            faixa=request.form['faixa']
        )

        codigo_acesso = request.form.get('codigo_acesso', '').strip()
        if not codigo_acesso:
            flash('Informe o código de acesso do aluno.', 'warning')
            return render_template('novo_aluno.html')

        aluno.set_codigo_acesso(codigo_acesso)

        db.session.add(aluno)
        db.session.commit()

        flash(f'Aluno cadastrado com matrícula {nova_matricula}!', 'success')
        return redirect(url_for('listar_alunos'))

    return render_template('novo_aluno.html')

@app.route('/listar_alunos')
@login_required
def listar_alunos():
    alunos = Aluno.query.all()
    return render_template('listar_alunos.html', alunos=alunos)

@app.route('/listar_horarios')
@login_required
def listar_horarios():
    horarios = Horario.query.all()
    return render_template('listar_horarios.html', horarios=horarios)

@app.route('/gerenciar_horarios', methods=['GET', 'POST'])
@login_required
def gerenciar_horarios():
    if request.method == 'POST':
        dia_semana = request.form.get('dia_semana')
        hora = request.form.get('hora')
        faixa_inicio = request.form.get('faixa_inicio')
        faixa_fim = request.form.get('faixa_fim')
        plano = request.form.get('plano')

        if not dia_semana or not hora:
            flash('Preencha dia e hora.', 'warning')
            return redirect(url_for('gerenciar_horarios'))

        if plano in ('Infantil', 'Tigre'):
            faixas_range = FAIXAS_ORDER[:]
        else:
            if not faixa_inicio or not faixa_fim:
                flash('Informe faixa inicial e faixa final ou selecione um plano.', 'warning')
                return redirect(url_for('gerenciar_horarios'))

            if faixa_inicio not in FAIXAS_ORDER or faixa_fim not in FAIXAS_ORDER:
                flash('Faixa inicial ou final inválida.', 'danger')
                return redirect(url_for('gerenciar_horarios'))

            i_start = FAIXAS_ORDER.index(faixa_inicio)
            i_end = FAIXAS_ORDER.index(faixa_fim)
            if i_start > i_end:
                i_start, i_end = i_end, i_start

            faixas_range = FAIXAS_ORDER[i_start:i_end + 1]

        Horario.query.filter(
            Horario.dia_semana == dia_semana,
            Horario.hora == hora,
            ~Horario.faixa.in_(faixas_range)
        ).delete(synchronize_session=False)

        for faixa in faixas_range:
            existe = Horario.query.filter_by(
                dia_semana=dia_semana,
                hora=hora,
                faixa=faixa
            ).first()
            if not existe:
                db.session.add(Horario(dia_semana=dia_semana, hora=hora, faixa=faixa))

        db.session.commit()
        flash('Horários atualizados para este dia e horário.', 'success')
        return redirect(url_for('gerenciar_horarios'))

    filtro_dia = request.args.get('filtro_dia')
    filtro_hora = request.args.get('filtro_hora')
    filtro_faixa = request.args.get('filtro_faixa')
    filtro_plano = request.args.get('filtro_plano')

    query = Horario.query

    if filtro_dia:
        query = query.filter(Horario.dia_semana == filtro_dia)
    if filtro_hora:
        query = query.filter(Horario.hora == filtro_hora)
    if filtro_faixa:
        query = query.filter(Horario.faixa == filtro_faixa)

    horarios = query.order_by(Horario.dia_semana, Horario.hora, Horario.faixa).all()

    todos = Horario.query.all()
    dias_disponiveis = sorted(
        {h.dia_semana for h in todos},
        key=lambda d: ['Segunda','Terça','Quarta','Quinta','Sexta','Sábado','Domingo'].index(d)
        if d in ['Segunda','Terça','Quarta','Quinta','Sexta','Sábado','Domingo'] else 99
    )
    horas_disponiveis = sorted({h.hora for h in todos})
    faixas_disponiveis = sorted(
        {h.faixa for h in todos},
        key=lambda f: FAIXAS_ORDER.index(f) if f in FAIXAS_ORDER else 999
    )

    return render_template(
        'gerenciar_horarios.html',
        horarios=horarios,
        FAIXAS_ORDER=FAIXAS_ORDER,
        dias_disponiveis=dias_disponiveis,
        horas_disponiveis=horas_disponiveis,
        faixas_disponiveis=faixas_disponiveis,
        filtro_dia=filtro_dia,
        filtro_hora=filtro_hora,
        filtro_faixa=filtro_faixa,
        filtro_plano=filtro_plano
    )

@app.route('/excluir_horario/<int:horario_id>')
@login_required
def excluir_horario(horario_id):
    horario = Horario.query.get_or_404(horario_id)
    db.session.delete(horario)
    db.session.commit()
    flash('Horário excluído com sucesso!', 'success')
    return redirect(url_for('listar_horarios'))

@app.route('/agendar_aula/<int:aluno_id>', methods=['POST'])
def agendar_aula(aluno_id):
    horario_id = request.form['horario_id']
    aluno = Aluno.query.get_or_404(aluno_id)

    agendamento_existente = Agendamento.query.filter_by(aluno_id=aluno_id, horario_id=horario_id).first()
    if agendamento_existente:
        faixa = aluno.faixa
        horarios = Horario.query.filter_by(faixa=faixa).all()
        flash('Você já agendou esse horário!', 'danger')
        return render_template('horarios_aluno.html',
                               aluno=aluno,
                               horarios=horarios,
                               CUTOFF_HOUR=CUTOFF_HOUR)

    horario_escolhido = Horario.query.get_or_404(horario_id)
    hoje = datetime.now()
    weekday_map = {0: 'Segunda', 1: 'Terça', 2: 'Quarta', 3: 'Quinta', 4: 'Sexta', 5: 'Sábado', 6: 'Domingo'}
    hoje_nome = weekday_map[hoje.weekday()]
    if hoje_nome == horario_escolhido.dia_semana and hoje.hour >= CUTOFF_HOUR:
        faixa = aluno.faixa
        horarios = Horario.query.filter_by(faixa=faixa).all()
        flash(f'Agendamento para hoje só permitido até as {CUTOFF_HOUR}:00.', 'danger')
        return render_template('horarios_aluno.html',
                               aluno=aluno,
                               horarios=horarios,
                               CUTOFF_HOUR=CUTOFF_HOUR)

    novo_agendamento = Agendamento(aluno_id=aluno_id, horario_id=horario_id)
    db.session.add(novo_agendamento)
    db.session.commit()

    flash('Aula agendada com sucesso!', 'success')
    return redirect(url_for('index'))

@app.route('/editar_horario/<int:horario_id>', methods=['GET', 'POST'])
@login_required
def editar_horario(horario_id):
    horario = Horario.query.get_or_404(horario_id)

    if request.method == 'POST':
        horario.dia_semana = request.form['dia_semana']
        horario.hora = request.form['hora']
        horario.faixa = request.form['faixa']

        db.session.commit()
        flash('Horário atualizado com sucesso!', 'success')
        return redirect(url_for('gerenciar_horarios'))

    return render_template('editar_horario.html', horario=horario)

@app.route('/listar_agendamentos')
@login_required
def listar_agendamentos():
    agendamentos = Agendamento.query.all()
    return render_template('listar_agendamentos.html', agendamentos=agendamentos)

@app.route('/excluir_aluno/<int:aluno_id>')
@login_required
def excluir_aluno(aluno_id):
    aluno = Aluno.query.get_or_404(aluno_id)
    db.session.delete(aluno)
    db.session.commit()
    return redirect(url_for('listar_alunos'))

@app.route('/editar_aluno/<int:aluno_id>', methods=['GET', 'POST'])
@login_required
def editar_aluno(aluno_id):
    aluno = Aluno.query.get_or_404(aluno_id)

    if request.method == 'POST':
        aluno.numero_aluno = request.form['numero_aluno']
        aluno.nome = request.form['nome']
        aluno.cpf = request.form['cpf']
        aluno.data_nascimento = request.form['data_nascimento']
        aluno.email = request.form['email']
        aluno.telefone = request.form['telefone']
        aluno.faixa = request.form['faixa']

        idade_str = request.form.get('idade')
        aluno.idade = int(idade_str) if idade_str else None

        aluno.endereco = request.form.get('endereco') or None
        aluno.cidade = request.form.get('cidade') or None
        aluno.estado = request.form.get('estado') or None
        aluno.nome_pai = request.form.get('nome_pai') or None
        aluno.nome_mae = request.form.get('nome_mae') or None
        aluno.rg = request.form.get('rg') or None
        aluno.estado_civil = request.form.get('estado_civil') or None

        # Atualizar código de acesso, se preenchido
        novo_codigo = request.form.get('codigo_acesso', '').strip()
        if novo_codigo:
            aluno.set_codigo_acesso(novo_codigo)

        db.session.commit()
        flash("Aluno atualizado com sucesso!", "success")
        return redirect(url_for('listar_alunos'))

    return render_template('editar_aluno.html', aluno=aluno)

@app.route('/relatorio_agendamentos', methods=['GET', 'POST'])
@login_required
def relatorio_agendamentos():
    filtro_dia = request.args.get('dia_semana')
    filtro_hora = request.args.get('hora')
    filtro_faixa = request.args.get('faixa')

    query = Agendamento.query.join(Aluno).join(Horario)

    if filtro_dia:
        query = query.filter(Horario.dia_semana == filtro_dia)
    if filtro_hora:
        query = query.filter(Horario.hora == filtro_hora)
    if filtro_faixa:
        query = query.filter(Horario.faixa == filtro_faixa)

    agendamentos = query.all()

    return render_template(
        'relatorio_agendamentos.html',
        agendamentos=agendamentos,
        filtro_dia=filtro_dia,
        filtro_hora=filtro_hora,
        filtro_faixa=filtro_faixa
    )

@app.route('/calendar')
def calendar_view():
    today = datetime.now().date()
    holidays_list = sorted(load_holidays())
    return render_template('calendar.html', year=today.year, month=today.month, holidays=holidays_list)

@app.route('/api/available-days')
def api_available_days():
    try:
        year = int(request.args.get('year'))
        month = int(request.args.get('month'))
    except (TypeError, ValueError):
        today = datetime.now().date()
        year, month = today.year, today.month

    _, last_day = monthrange(year, month)
    available = []
    for day in range(1, last_day + 1):
        d = date(year, month, day)
        if d.weekday() == 6:
            continue
        if is_holiday(d):
            continue
        available.append(d.isoformat())

    return {'year': year, 'month': month, 'available_days': available, 'holidays': sorted(load_holidays())}

@app.route('/editar_calendario', methods=['GET', 'POST'])
@login_required
def editar_calendario():
    if not current_user.is_authenticated:
        flash('Acesso negado!', 'danger')
        return redirect(url_for('index'))

    holidays = sorted(load_holidays())

    if request.method == 'POST':
        nova_data = request.form.get('data')
        if nova_data:
            hs = load_holidays()
            hs.add(nova_data)
            with open(HOLIDAYS_PATH, 'w', encoding='utf-8') as f:
                json.dump(sorted(hs), f, indent=2, ensure_ascii=False)
            flash(f'Feriado {nova_data} adicionado com sucesso!', 'success')
        return redirect(url_for('editar_calendario'))

    return render_template('editar_calendario.html', holidays=holidays)

@app.route('/gerenciar_bloqueios', methods=['GET', 'POST'])
@login_required
def gerenciar_bloqueios():
    bloqueios = load_cancelamentos()
    data_hoje = datetime.now().date().isoformat()

    if request.method == 'POST':
        data = request.form.get('data')
        horarios_liberados = request.form.getlist('horarios')

        if not data:
            flash('Selecione uma data.', 'warning')
            return redirect(url_for('gerenciar_bloqueios'))

        bloqueios[data] = horarios_liberados
        save_cancelamentos(bloqueios)
        flash(f'Bloqueio salvo para o dia {data}.', 'success')
        return redirect(url_for('gerenciar_bloqueios'))

    return render_template(
        'gerenciar_bloqueios.html',
        bloqueios=bloqueios,
        horarios=Horario.query.order_by(Horario.dia_semana, Horario.hora).all(),
        data_hoje=data_hoje
    )

@app.route('/remover_bloqueio/<data>', methods=['POST'])
@login_required
def remover_bloqueio(data):
    bloqueios = load_cancelamentos()

    if data in bloqueios:
        del bloqueios[data]
        save_cancelamentos(bloqueios)
        flash(f'Bloqueio do dia {data} removido com sucesso!', 'success')
    else:
        flash('Nenhum bloqueio encontrado para esta data.', 'warning')

    return redirect(url_for('gerenciar_bloqueios'))

@app.route('/remover_feriado/<data>')
@login_required
def remover_feriado(data):
    hs = load_holidays()
    if data in hs:
        hs.remove(data)
        with open(HOLIDAYS_PATH, 'w', encoding='utf-8') as f:
            json.dump(sorted(hs), f, indent=2, ensure_ascii=False)
        flash(f'Feriado {data} removido com sucesso!', 'success')
    else:
        flash('Data não encontrada.', 'warning')
    return redirect(url_for('editar_calendario'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    app.run(debug=True)
