import dash
from dash import html, dcc, Input, Output, State, ctx
import re
import sqlite3
from datetime import datetime
import os

# ========== CONFIGURAÇÃO INICIAL ==========
app = dash.Dash(__name__, 
                meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1.0"}],
                suppress_callback_exceptions=True)
app.title = "JM Eletro Service - Teste de Capacitores"

# Criar banco de dados SQLite para histórico
def init_db():
    os.makedirs('data', exist_ok=True)
    conn = sqlite3.connect('data/tests.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS capacitor_tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            uf_nominal REAL,
            voltage_nominal REAL,
            kvar_nominal REAL,
            frequency INTEGER,
            reference_value REAL,
            tolerance_cap INTEGER,
            tolerance_voltage INTEGER,
            voltage_measured REAL,
            uf_measured REAL,
            current_measured REAL,
            voltage_status TEXT,
            capacitance_status TEXT,
            current_status TEXT,
            final_result TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# ========== FUNÇÕES AUXILIARES ==========
def parse_number(value):
    """Converte string para float, aceitando vírgula como decimal"""
    if not value:
        return None
    normalized = str(value).strip().replace(',', '.')
    try:
        return float(normalized)
    except ValueError:
        return None

def format_br(num, decimals=2):
    """Formata número para padrão brasileiro"""
    if num is None:
        return "-"
    return f"{num:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")

def calculate_expected_current(kvar_nominal, voltage_nominal, voltage_measured):
    """Calcula corrente esperada ajustada pela tensão real (kVAR ∝ V²)"""
    kvar_adjusted = kvar_nominal * (voltage_measured / voltage_nominal) ** 2
    expected_current = (kvar_adjusted * 1000) / (voltage_measured * 1.732)
    return expected_current

def save_test_result(data, results):
    """Salva resultado do teste no banco de dados"""
    try:
        conn = sqlite3.connect('data/tests.db')
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO capacitor_tests (
                timestamp, uf_nominal, voltage_nominal, kvar_nominal, frequency,
                reference_value, tolerance_cap, tolerance_voltage,
                voltage_measured, uf_measured, current_measured,
                voltage_status, capacitance_status, current_status, final_result
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            data.get('uf_nominal'), data.get('voltage_nominal'), data.get('kvar_nominal'),
            data.get('frequency'), data.get('reference_value'),
            data.get('tolerance_cap'), data.get('tolerance_voltage'),
            data.get('voltage_measured'), data.get('uf_measured'),
            data.get('current_measured'),
            results['voltage_status'], results['capacitance_status'],
            results['current_status'], results['final_result']
        ))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Erro ao salvar: {e}")
        return False

# ========== LAYOUT ==========
app.layout = html.Div([
    # Header com Logo
    html.Div([
        html.Div("⚡ JM ELETRO SERVICE", className="logo-text"),
        html.Div("Da instalação à automação, tudo com segurança.", className="logo-subtitle")
    ], className="logo-section"),

    html.H1("🔋 Teste de Capacitores Trifásicos", style={'textAlign': 'center', 'color': '#1e3c72'}),
    html.P("Validação conforme IEC 60831", className="subtitle", style={'textAlign': 'center'}),

    # Info Box
    html.Div([
        html.Strong(" Sequência de Teste:"), html.Br(),
        "1️⃣ Preencha dados nominais da etiqueta", html.Br(),
        "2️⃣ Meça a tensão da rede (passo obrigatório)", html.Br(),
        "3️⃣ Meça a capacitância", html.Br(),
        "4️⃣ Meça a corrente", html.Br(),
        "5️⃣ Sistema valida automaticamente"
    ], className="info-box"),

    # Card: Dados do Capacitor
    html.Div([
        html.H3([html.Span("📋", style={'marginRight': '8px'}), 
                "Insira os dados da etiqueta do capacitor"]),
        
        html.Div([
            html.Div([
                html.Label("Capacitância Nominal (μF)"),
                dcc.Input(id='uf_nominal', type='text', placeholder='Ex: 45,7', 
                         inputMode='decimal', className='form-input'),
                html.Div("Valor da etiqueta (3x __ μF)", className='hint')
            ], className='form-group'),
            html.Div([
                html.Label("Tensão Nominal (V)"),
                dcc.Input(id='voltage_nominal', type='text', placeholder='Ex: 220', 
                         inputMode='decimal', className='form-input')
            ], className='form-group')
        ], className='input-row'),

        html.Div([
            html.Div([
                html.Label("Potência Nominal (kVAR)"),
                dcc.Input(id='kvar_nominal', type='text', placeholder='Ex: 2,5', 
                         inputMode='decimal', className='form-input'),
                html.Div("Em 60Hz na tensão nominal", className='hint')
            ], className='form-group'),
            html.Div([
                html.Label("Frequência"),
                dcc.Dropdown(
                    id='frequency',
                    options=[{'label': '50 Hz', 'value': 50}, {'label': '60 Hz', 'value': 60}],
                    value=60, clearable=False, className='form-select'
                )
            ], className='form-group')
        ], className='input-row'),

        html.Div([
            html.Label("Valor de Referência (μF × 1,5)"),
            dcc.Input(id='reference_value', type='text', placeholder='Ex: 68,55', 
                     inputMode='decimal', className='form-input'),
            html.Div("Calcule: capacitância nominal × 1,5", className='hint')
        ], className='form-group')
    ], className='card'),

    # Card: Configuração de Tolerância
    html.Div([
        html.H3([html.Span("⚙️", style={'marginRight': '8px'}), "Configuração de Tolerância"]),
        html.Div([
            html.Div([
                html.Label("Tolerância Capacitância (%)"),
                dcc.Dropdown(
                    id='tolerance_cap',
                    options=[
                        {'label': '±5% (Padrão IEC)', 'value': 5},
                        {'label': '±10% (Máximo)', 'value': 10},
                        {'label': '±3% (Rigoroso)', 'value': 3}
                    ], value=5, clearable=False, className='form-select'
                )
            ], className='form-group'),
            html.Div([
                html.Label("Tolerância Tensão (%)"),
                dcc.Dropdown(
                    id='tolerance_voltage',
                    options=[
                        {'label': '±10% (Padrão)', 'value': 10},
                        {'label': '±5% (Restrito)', 'value': 5},
                        {'label': '±15% (Amplo)', 'value': 15}
                    ], value=10, clearable=False, className='form-select'
                )
            ], className='form-group')
        ], className='input-row'),
        html.Div([
            html.Strong("Normas de Referência:"), html.Br(),
            "IEC 60831-1: ±5% capacitância", html.Br(),
            "Rede elétrica: ±10% tensão (padrão brasileiro)"
        ], className='tolerance-info')
    ], className='card'),

    # Passo 1: Medição de Tensão
    html.Div([
        html.H3([html.Span("1", className='step-indicator'), "Medição de Tensão (Obrigatório)"]),
        html.Div([
            html.Label("Tensão Medida na Rede (V)"),
            dcc.Input(id='voltage_measured', type='text', placeholder='Ex: 218', 
                     inputMode='decimal', className='form-input'),
            html.Div("Meça com multímetro antes do teste", className='hint')
        ], className='form-group'),
        html.Button("Validar Tensão", id='btn_voltage', n_clicks=0, 
                   className='btn btn-voltage'),
        html.Div(id='result_voltage', className='result')
    ], className='card', style={'borderLeftColor': '#e74c3c'}),

    # Passo 2: Teste de Capacitância
    html.Div([
        html.H3([html.Span("2", className='step-indicator'), "Teste de Capacitância"]),
        html.Div([
            html.Label("Capacitância Medida (μF)"),
            dcc.Input(id='uf_measured', type='text', placeholder='Ex: 44,2', 
                     inputMode='decimal', className='form-input'),
            html.Div("Valor medido com capacímetro", className='hint')
        ], className='form-group'),
        html.Button("Validar Capacitância", id='btn_capacitance', n_clicks=0, 
                   className='btn btn-capacitance'),
        html.Div(id='result_capacitance', className='result')
    ], className='card', style={'borderLeftColor': '#28a745'}),

    # Passo 3: Teste de Corrente
    html.Div([
        html.H3([html.Span("3", className='step-indicator'), "Teste de Corrente"]),
        html.Div([
            html.Label("Corrente Medida (A)"),
            dcc.Input(id='current_measured', type='text', placeholder='Ex: 6,55', 
                     inputMode='decimal', className='form-input'),
            html.Div("Meça com alicate amperímetro", className='hint')
        ], className='form-group'),
        html.Button("Validar Corrente", id='btn_current', n_clicks=0, 
                   className='btn btn-current'),
        html.Div(id='result_current', className='result')
    ], className='card', style={'borderLeftColor': '#f39c12'}),

    # Resultado Final
    html.Div(id='final_result', className='final-result'),

    # Warning Box
    html.Div([
        html.Span("⚠️", style={'marginRight': '5px'}),
        html.Strong("ATENÇÃO:"), html.Br(),
        "Se qualquer teste estiver fora da tolerância,", html.Br(),
        "o capacitor deve ser ", html.Strong("REPROVADO"), " e substituído."
    ], className='warning-box'),

    html.Button("🔄 Novo Teste", id='btn_reset', className='btn btn-secondary'),
    
    # Store para estado interno
    dcc.Store(id='test-state', data={'voltageOK': False, 'capacitanceOK': False, 'currentOK': False})
], className='container')

# ========== CSS INLINE (mesmo estilo do HTML original) ==========
app.index_string = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    {%metas%}
    <title>{%title%}</title>
    {%favicon%}
    {%css%}
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #1e3c72, #2a5298);
            padding: 20px;
            min-height: 100vh;
            color: #333;
        }
        .container {
            max-width: 650px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.3);
        }
        .logo-section {
            text-align: center;
            margin-bottom: 20px;
            padding: 20px;
            background: linear-gradient(135deg, #2c3e50 0%, #1a252f 100%);
            border-radius: 10px;
        }
        .logo-text {
            font-size: 2rem;
            font-weight: bold;
            background: linear-gradient(135deg, #f1c40f 0%, #f39c12 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
            margin-bottom: 5px;
        }
        .logo-subtitle {
            color: #ecf0f1;
            font-size: 0.9rem;
            font-style: italic;
        }
        .subtitle {
            text-align: center;
            color: #666;
            margin-bottom: 20px;
            font-size: 0.9rem;
        }
        .info-box {
            background: #fff3cd;
            border: 2px solid #ffc107;
            border-radius: 10px;
            padding: 15px;
            margin-bottom: 20px;
            font-size: 0.85rem;
            color: #856404;
        }
        .card {
            background: #f8f9fa;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 20px;
            border-left: 4px solid #1e3c72;
        }
        .card h3 {
            color: #1e3c72;
            margin-bottom: 15px;
            font-size: 1.1rem;
            display: flex;
            align-items: center;
        }
        .form-group { margin-bottom: 15px; }
        label {
            display: block;
            margin-bottom: 5px;
            font-weight: 600;
            color: #555;
            font-size: 0.9rem;
        }
        .hint {
            font-size: 0.8rem;
            color: #666;
            margin-top: 3px;
            font-style: italic;
        }
        .form-input, .form-select {
            width: 100%;
            padding: 12px;
            border: 2px solid #ddd;
            border-radius: 8px;
            font-size: 16px;
            transition: border-color 0.3s;
        }
        .form-input:focus, .form-select:focus {
            outline: none;
            border-color: #1e3c72;
        }
        .input-row {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
        }
        .btn {
            width: 100%;
            padding: 14px;
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: background 0.3s;
            margin-top: 10px;
        }
        .btn-voltage { background: #e74c3c; }
        .btn-voltage:hover { background: #c0392b; }
        .btn-capacitance { background: #28a745; }
        .btn-capacitance:hover { background: #218838; }
        .btn-current { background: #f39c12; }
        .btn-current:hover { background: #d68910; }
        .btn-secondary {
            background: #6c757d;
            margin-top: 5px;
        }
        .btn-secondary:hover { background: #5a6268; }
        .result {
            margin-top: 15px;
            padding: 15px;
            border-radius: 8px;
            font-weight: 600;
            display: none;
        }
        .result.success {
            background: #d4edda;
            color: #155724;
            border: 2px solid #28a745;
            display: block;
        }
        .result.error {
            background: #f8d7da;
            color: #721c24;
            border: 2px solid #dc3545;
            display: block;
        }
        .result.warning {
            background: #fff3cd;
            color: #856404;
            border: 2px solid #ffc107;
            display: block;
        }
        .tolerance-info {
            background: white;
            border: 2px dashed #1e3c72;
            border-radius: 8px;
            padding: 12px;
            margin-top: 10px;
            text-align: center;
        }
        .tolerance-info strong {
            display: block;
            margin-bottom: 8px;
            color: #1e3c72;
        }
        .status-badge {
            display: inline-block;
            padding: 10px 20px;
            border-radius: 25px;
            font-weight: bold;
            margin-top: 10px;
            font-size: 1.1rem;
        }
        .status-ok {
            background: #28a745;
            color: white;
        }
        .status-fail {
            background: #dc3545;
            color: white;
        }
        .warning-box {
            margin-top: 20px;
            padding: 15px;
            background: #f8d7da;
            border-radius: 8px;
            color: #721c24;
            font-size: 0.85rem;
            text-align: center;
            border: 2px solid #dc3545;
        }
        .calculation-box {
            background: white;
            padding: 12px;
            border-radius: 8px;
            margin-top: 10px;
            font-family: 'Courier New', monospace;
            font-size: 0.85rem;
            border-left: 3px solid #1e3c72;
        }
        .final-result {
            text-align: center;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 10px;
            margin-top: 20px;
        }
        .highlight {
            font-size: 1.2rem;
            font-weight: bold;
            margin: 10px 0;
        }
        .step-indicator {
            background: #1e3c72;
            color: white;
            width: 30px;
            height: 30px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            margin-right: 10px;
            font-weight: bold;
        }
    </style>
</head>
<body>
    {%app_entry%}
    <footer>
        {%config%}
        {%scripts%}
        {%renderer%}
    </footer>
</body>
</html>
'''

# ========== CALLBACKS ==========

@app.callback(
    Output('result_voltage', 'className'),
    Output('result_voltage', 'children'),
    Output('test-state', 'data', allow_duplicate=True),
    Input('btn_voltage', 'n_clicks'),
    State('voltage_nominal', 'value'),
    State('voltage_measured', 'value'),
    State('tolerance_voltage', 'value'),
    State('test-state', 'data'),
    prevent_initial_call=True
)
def validate_voltage(n_clicks, voltage_nominal, voltage_measured, tolerance_voltage, test_state):
    if n_clicks == 0:
        return dash.no_update, dash.no_update, dash.no_update
    
    nominal = parse_number(voltage_nominal)
    measured = parse_number(voltage_measured)
    tolerance = int(tolerance_voltage) if tolerance_voltage else 10
    
    result_div_class = 'result'
    result_html = []
    
    if nominal is None:
        result_div_class += ' error'
        result_html = '⚠️ Preencha a tensão nominal primeiro'
        return result_div_class, result_html, test_state
    
    if measured is None:
        result_div_class += ' error'
        result_html = '⚠️ Meça e informe a tensão da rede'
        return result_div_class, result_html, test_state
    
    tolerance_factor = tolerance / 100
    min_voltage = nominal * (1 - tolerance_factor)
    max_voltage = nominal * (1 + tolerance_factor)
    deviation = ((measured - nominal) / nominal) * 100
    
    html_content = [
        html.Div([
            html.Strong("Validação de Tensão:"), html.Br(),
            f"Tensão nominal: {format_br(nominal)} V", html.Br(),
            f"Tensão medida: {format_br(measured)} V", html.Br(),
            f"Tolerância: ±{tolerance}%", html.Br(),
            f"Faixa aceitável: {format_br(min_voltage)} V a {format_br(max_voltage)} V", html.Br(),
            f"Desvio: {'+' if deviation >= 0 else ''}{format_br(deviation, 1)}%"
        ], className='calculation-box')
    ]
    
    if min_voltage <= measured <= max_voltage:
        test_state['voltageOK'] = True
        result_div_class += ' success'
        html_content.append(
            html.Div([
                html.Span("✅ TENSÃO OK", className='status-badge status-ok')
            ], style={'textAlign': 'center', 'marginTop': '10px'})
        )
    else:
        test_state['voltageOK'] = False
        result_div_class += ' error'
        html_content.extend([
            html.Div([
                html.Span("❌ TENSÃO FORA", className='status-badge status-fail')
            ], style={'textAlign': 'center', 'marginTop': '10px'}),
            html.Div([
                html.Strong("Atenção:"), " Tensão fora da faixa", html.Br(),
                "Ajuste a rede ou use estabilizador"
            ], style={'textAlign': 'center', 'marginTop': '10px', 'color': '#721c24'})
        ])
    
    return result_div_class, html_content, test_state


@app.callback(
    Output('result_capacitance', 'className'),
    Output('result_capacitance', 'children'),
    Output('test-state', 'data', allow_duplicate=True),
    Input('btn_capacitance', 'n_clicks'),
    State('uf_nominal', 'value'),
    State('reference_value', 'value'),
    State('uf_measured', 'value'),
    State('tolerance_cap', 'value'),
    State('test-state', 'data'),
    prevent_initial_call=True
)
def validate_capacitance(n_clicks, uf_nominal, reference_value, uf_measured, tolerance, test_state):
    if n_clicks == 0:
        return dash.no_update, dash.no_update, dash.no_update
    
    nominal = parse_number(uf_nominal)
    reference = parse_number(reference_value)
    measured = parse_number(uf_measured)
    tol = int(tolerance) if tolerance else 5
    
    result_div_class = 'result'
    
    if nominal is None or reference is None:
        result_div_class += ' error'
        return result_div_class, '⚠️ Preencha capacitância nominal e valor de referência', test_state
    
    tolerance_factor = tol / 100
    min_acceptable = reference * (1 - tolerance_factor)
    max_acceptable = reference * (1 + tolerance_factor)
    
    html_content = [
        html.Div([
            html.Strong("Validação:"), html.Br(),
            f"Valor de referência: {format_br(reference)}", html.Br(),
            f"Tolerância: ±{tol}%", html.Br(),
            f"Faixa aceitável: {format_br(min_acceptable)} a {format_br(max_acceptable)}"
        ], className='calculation-box')
    ]
    
    if measured is not None:
        deviation = ((measured - reference) / reference) * 100
        abs_deviation = abs(deviation)
        
        if abs_deviation <= tol:
            test_state['capacitanceOK'] = True
            result_div_class += ' success'
            html_content.extend([
                html.Div([
                    html.Strong(f"Medição: {format_br(measured)}"), html.Br(),
                    f"Desvio: {'+' if deviation >= 0 else ''}{format_br(deviation, 1)}%", html.Br(),
                    html.Span("✅ APROVADO", className='status-badge status-ok')
                ], style={'textAlign': 'center', 'marginTop': '10px'})
            ])
        else:
            test_state['capacitanceOK'] = False
            result_div_class += ' error'
            html_content.extend([
                html.Div([
                    html.Strong(f"Medição: {format_br(measured)}"), html.Br(),
                    f"Desvio: {'+' if deviation >= 0 else ''}{format_br(deviation, 1)}%", html.Br(),
                    html.Span("❌ REPROVADO", className='status-badge status-fail')
                ], style={'textAlign': 'center', 'marginTop': '10px'}),
                html.Div([
                    html.Strong("Fora da tolerância!"), html.Br(),
                    "Substituir capacitor"
                ], style={'textAlign': 'center', 'marginTop': '10px', 'color': '#721c24'})
            ])
    else:
        test_state['capacitanceOK'] = True  # Aguardando medição
        result_div_class += ' warning'
        html_content.append(html.Br(), "⚠️ Sem medição para validar")
    
    return result_div_class, html_content, test_state


@app.callback(
    Output('result_current', 'className'),
    Output('result_current', 'children'),
    Output('test-state', 'data', allow_duplicate=True),
    Input('btn_current', 'n_clicks'),
    State('kvar_nominal', 'value'),
    State('voltage_nominal', 'value'),
    State('voltage_measured', 'value'),
    State('current_measured', 'value'),
    State('tolerance_cap', 'value'),
    State('test-state', 'data'),
    prevent_initial_call=True
)
def validate_current(n_clicks, kvar_nominal, voltage_nominal, voltage_measured, 
                   current_measured, tolerance, test_state):
    if n_clicks == 0:
        return dash.no_update, dash.no_update, dash.no_update
    
    kvar = parse_number(kvar_nominal)
    v_nom = parse_number(voltage_nominal)
    v_meas = parse_number(voltage_measured)
    i_meas = parse_number(current_measured)
    tol = int(tolerance) if tolerance else 5
    
    result_div_class = 'result'
    
    if kvar is None or v_nom is None:
        result_div_class += ' error'
        return result_div_class, '⚠️ Preencha kVAR e tensão nominal', test_state
    
    if v_meas is None:
        result_div_class += ' error'
        return result_div_class, '⚠️ Meça a tensão primeiro (Passo 1)', test_state
    
    # Cálculo ajustado
    kvar_adjusted = kvar * (v_meas / v_nom) ** 2
    expected_current = (kvar_adjusted * 1000) / (v_meas * 1.732)
    
    tolerance_factor = tol / 100
    min_current = expected_current * (1 - tolerance_factor)
    max_current = expected_current * (1 + tolerance_factor)
    
    html_content = [
        html.Div([
            html.Strong("Cálculo Ajustado:"), html.Br(),
            f"Tensão nominal: {format_br(v_nom)} V", html.Br(),
            f"Tensão medida: {format_br(v_meas)} V", html.Br(),
            f"kVAR nominal: {format_br(kvar)}", html.Br(),
            f"kVAR ajustado: {format_br(kvar_adjusted)} (proporcional a V²)", html.Br(),
            html.Br(),
            "I esperada = (kVAR × 1000) ÷ (V × √3)", html.Br(),
            f"I = ({format_br(kvar_adjusted)} × 1000) ÷ ({format_br(v_meas)} × 1,732)", html.Br(),
            html.Strong(f"I esperada = {format_br(expected_current)} A"), html.Br(),
            html.Br(),
            f"Tolerância: ±{tol}%", html.Br(),
            f"Faixa: {format_br(min_current)} A a {format_br(max_current)} A"
        ], className='calculation-box')
    ]
    
    if i_meas is not None:
        deviation = ((i_meas - expected_current) / expected_current) * 100
        abs_deviation = abs(deviation)
        
        if abs_deviation <= tol:
            test_state['currentOK'] = True
            result_div_class += ' success'
            html_content.extend([
                html.Div([
                    html.Strong(f"Medição: {format_br(i_meas)} A"), html.Br(),
                    f"Desvio: {'+' if deviation >= 0 else ''}{format_br(deviation, 1)}%", html.Br(),
                    html.Span("✅ APROVADO", className='status-badge status-ok')
                ], style={'textAlign': 'center', 'marginTop': '10px'})
            ])
        else:
            test_state['currentOK'] = False
            result_div_class += ' error'
            html_content.extend([
                html.Div([
                    html.Strong(f"Medição: {format_br(i_meas)} A"), html.Br(),
                    f"Desvio: {'+' if deviation >= 0 else ''}{format_br(deviation, 1)}%", html.Br(),
                    html.Span("❌ REPROVADO", className='status-badge status-fail')
                ], style={'textAlign': 'center', 'marginTop': '10px'})
            ])
    else:
        test_state['currentOK'] = True
        result_div_class += ' warning'
        html_content.extend([html.Br(), "⚠️ Sem medição para validar"])
    
    return result_div_class, html_content, test_state


@app.callback(
    Output('final_result', 'children'),
    Input('test-state', 'data')
)
def update_final_result(test_state):
    if test_state is None:
        return html.P("Execute os testes na sequência", style={'color': '#666'})
    
    v_ok = test_state.get('voltageOK', False)
    c_ok = test_state.get('capacitanceOK', False)
    i_ok = test_state.get('currentOK', False)
    
    if v_ok and c_ok and i_ok:
        return html.Div([
            html.Div([
                html.Span("✅ CAPACITOR APROVADO", 
                         className='status-badge status-ok',
                         style={'fontSize': '1.3rem', 'padding': '15px 30px'})
            ], className='highlight', style={'color': '#155724'}),
            html.P([
                "Todos os testes dentro da tolerância", html.Br(),
                html.Strong("Capacitor apto para operação")
            ], style={'marginTop': '15px', 'color': '#155724'})
        ])
    elif not v_ok or not c_ok or not i_ok:
        reasons = []
        if not v_ok: reasons.append("• Tensão fora da faixa")
        if not c_ok: reasons.append("• Capacitância fora da norma")
        if not i_ok: reasons.append("• Corrente fora do esperado")
        
        return html.Div([
            html.Div([
                html.Span("❌ REPROVADO", 
                         className='status-badge status-fail',
                         style={'fontSize': '1.3rem', 'padding': '15px 30px'})
            ], className='highlight', style={'color': '#721c24'}),
            html.P([
                html.Strong("Um ou mais testes fora da tolerância"), html.Br(),
                html.Br(*reasons, sep=html.Br())
            ], style={'marginTop': '15px', 'color': '#721c24'})
        ])
    
    return html.P("Execute os testes na sequência", style={'color': '#666'})


@app.callback(
    Output('uf_nominal', 'value'),
    Output('voltage_nominal', 'value'),
    Output('kvar_nominal', 'value'),
    Output('frequency', 'value'),
    Output('reference_value', 'value'),
    Output('voltage_measured', 'value'),
    Output('uf_measured', 'value'),
    Output('current_measured', 'value'),
    Output('result_voltage', 'children'),
    Output('result_voltage', 'className'),
    Output('result_capacitance', 'children'),
    Output('result_capacitance', 'className'),
    Output('result_current', 'children'),
    Output('result_current', 'className'),
    Output('final_result', 'children'),
    Output('test-state', 'data', allow_duplicate=True),
    Input('btn_reset', 'n_clicks'),
    prevent_initial_call=True
)
def reset_test(n_clicks):
    if n_clicks == 0:
        return [dash.no_update] * 16
    
    return [
        '', '', '', 60, '', '', '', '',  # Inputs
        '', 'result', '', 'result', '', 'result',  # Results hidden
        html.P("Execute os testes na sequência", style={'color': '#666'}),  # Final
        {'voltageOK': False, 'capacitanceOK': False, 'currentOK': False}  # State
    ]


# Callback para salvar automaticamente quando todos os testes forem concluídos
@app.callback(
    Output('final_result', 'children', allow_duplicate=True),
    Input('test-state', 'data'),
    State('uf_nominal', 'value'),
    State('voltage_nominal', 'value'),
    State('kvar_nominal', 'value'),
    State('frequency', 'value'),
    State('reference_value', 'value'),
    State('tolerance_cap', 'value'),
    State('tolerance_voltage', 'value'),
    State('voltage_measured', 'value'),
    State('uf_measured', 'value'),
    State('current_measured', 'value'),
    prevent_initial_call=True
)
def auto_save_test(test_state, *input_values):
    if test_state is None:
        return dash.no_update
    
    # Salvar apenas quando todos os 3 testes estiverem OK ou REPROVADO
    if test_state.get('voltageOK') is not None and \
       test_state.get('capacitanceOK') is not None and \
       test_state.get('currentOK') is not None:
        
        data = {
            'uf_nominal': parse_number(input_values[0]),
            'voltage_nominal': parse_number(input_values[1]),
            'kvar_nominal': parse_number(input_values[2]),
            'frequency': input_values[3],
            'reference_value': parse_number(input_values[4]),
            'tolerance_cap': input_values[5],
            'tolerance_voltage': input_values[6],
            'voltage_measured': parse_number(input_values[7]),
            'uf_measured': parse_number(input_values[8]),
            'current_measured': parse_number(input_values[9]),
        }
        
        results = {
            'voltage_status': 'OK' if test_state.get('voltageOK') else 'FAIL',
            'capacitance_status': 'OK' if test_state.get('capacitanceOK') else 'FAIL',
            'current_status': 'OK' if test_state.get('currentOK') else 'FAIL',
            'final_result': 'APROVADO' if (test_state.get('voltageOK') and 
                                          test_state.get('capacitanceOK') and 
                                          test_state.get('currentOK')) else 'REPROVADO'
        }
        
        save_test_result(data, results)
    
    return dash.no_update


# ========== EXECUÇÃO ==========
if __name__ == '__main__':
    # Para desenvolvimento local
    app.run(debug=True, host='0.0.0.0', port=8050)