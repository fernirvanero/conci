import os
import base64
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, session, jsonify
from flask_login import login_required, current_user
import pandas as pd
from .models import db, ConceptMapping
from .reconciliation_engine import ReconciliationEngine
from io import BytesIO

main = Blueprint('main', __name__)

@main.route('/')
def index():
    return redirect(url_for('auth.login'))

@main.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html', name=current_user.name)

@main.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        # Crear directorio uploads si no existe
        os.makedirs('uploads', exist_ok=True)
        
        # Obtener archivos
        libro_mayor = request.files['libro_mayor']
        resumen_bancario = request.files['resumen_bancario']
        pendientes_file = request.files.get('pendientes_anterior')
        
        # Guardar archivos temporalmente
        libro_mayor_path = os.path.join('uploads', libro_mayor.filename)
        resumen_bancario_path = os.path.join('uploads', resumen_bancario.filename)
        libro_mayor.save(libro_mayor_path)
        resumen_bancario.save(resumen_bancario_path)
        
        # Cargar DataFrames
        df_libro_mayor = pd.read_excel(libro_mayor_path)
        df_resumen_bancario = pd.read_excel(resumen_bancario_path)
        
        # Cargar pendientes si existen
        df_pendientes = None
        if pendientes_file:
            pendientes_path = os.path.join('uploads', pendientes_file.filename)
            pendientes_file.save(pendientes_path)
            df_pendientes = pd.read_excel(pendientes_path)
        
        # Obtener mapeo de conceptos
        mappings = {m.description: m.movement_type for m in current_user.concept_mappings}
        
        # Ejecutar conciliación
        engine = ReconciliationEngine(mappings)
        resultados = engine.reconcile(df_resumen_bancario, df_libro_mayor, df_pendientes)
        
        # Generar reporte
        excel_report = engine.generate_excel_report(resultados)
        excel_data = excel_report.getvalue()
        
        # Preparar datos para gráfico
        total_conciliados = len(resultados['conciliados'])
        total_pendientes = len(resultados['pendientes'])
        total_no_conciliados = len(resultados['no_conciliados'])
        total = total_conciliados + total_pendientes + total_no_conciliados
        
        conciliados_pct = (total_conciliados / total) * 100 if total > 0 else 0
        pendientes_pct = (total_pendientes / total) * 100 if total > 0 else 0
        no_conciliados_pct = (total_no_conciliados / total) * 100 if total > 0 else 0
        
        # Guardar resultados en sesión
        session['results'] = {
            'conciliados': conciliados_pct,
            'pendientes': pendientes_pct,
            'no_conciliados': no_conciliados_pct,
            'excel_data': base64.b64encode(excel_data).decode('utf-8')
        }
        
        return redirect(url_for('main.results'))
    
    return render_template('upload.html')

@main.route('/results')
@login_required
def results():
    results = session.get('results', {})
    return render_template('results.html', 
        conciliados=results.get('conciliados', 0),
        pendientes=results.get('pendientes', 0),
        no_conciliados=results.get('no_conciliados', 0)
    )

@main.route('/download')
@login_required
def download():
    from io import BytesIO
    import base64
    
    excel_data_b64 = session.get('results', {}).get('excel_data', '')
    if not excel_data_b64:
        flash('No hay resultados para descargar', 'warning')
        return redirect(url_for('main.dashboard'))
    
    excel_data = base64.b64decode(excel_data_b64)
    return send_file(
        BytesIO(excel_data),
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        download_name='resultado_conciliacion.xlsx',
        as_attachment=True
    )

@main.route('/concepts', methods=['GET', 'POST'])
@login_required
def concepts():
    if request.method == 'POST':
        description = request.form.get('description')
        movement_type = request.form.get('movement_type')
        
        new_mapping = ConceptMapping(
            description=description,
            movement_type=movement_type,
            user_id=current_user.id
        )
        db.session.add(new_mapping)
        db.session.commit()
        flash('Concepto agregado exitosamente!', 'success')
        return redirect(url_for('main.concepts'))
    
    user_mappings = ConceptMapping.query.filter_by(user_id=current_user.id).all()
    return render_template('concepts.html', mappings=user_mappings)

@main.route('/get_progress')
@login_required
def get_progress():
    # Esta función se llamaría via AJAX para obtener el progreso
    return jsonify({
        'progress': 0,
        'status': 'No implementado'
    })