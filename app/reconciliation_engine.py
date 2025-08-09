import pandas as pd
from io import BytesIO

class ReconciliationEngine:
    def __init__(self, concept_mappings):
        self.mappings = concept_mappings
        self.progress = 0
        self.status = "Iniciando"
    
    def update_progress(self, value, status):
        self.progress = value
        self.status = status
    
    def classify_movements(self, df_bancario):
        """Clasifica movimientos usando el mapeo de conceptos"""
        self.update_progress(10, "Clasificando movimientos")
        
        # Crear función de mapeo
        def map_type(desc):
            normalized = desc.strip().lower() if isinstance(desc, str) else ''
            return self.mappings.get(normalized, 'No Clasificado')
        
        df_bancario['Tipo'] = df_bancario['Descripción'].apply(map_type)
        return df_bancario
    
    def reconcile(self, df_bancario, df_libro_mayor, df_pendientes=None):
        # Paso 1: Clasificar movimientos bancarios
        df_bancario = self.classify_movements(df_bancario)
        
        # Paso 2: Conciliar cheques por ID único
        self.update_progress(30, "Conciliando cheques")
        conciliados_cheques = pd.merge(
            df_libro_mayor[df_libro_mayor['Tipo Comprobante'].str.contains('Cheque', na=False)],
            df_bancario,
            left_on=['EXTRAE', 'Importe'],
            right_on=['Referencia', 'Importe'],
            how='inner',
            suffixes=('_libro', '_banco')
        )
        conciliados_cheques['Estado'] = 'Conciliado'
        
        # Identificar no conciliados
        libro_restante = df_libro_mayor[~df_libro_mayor.index.isin(conciliados_cheques.index)]
        bancario_restante = df_bancario[~df_bancario.index.isin(conciliados_cheques.index)]
        
        # Paso 3: Conciliar por tipo y importe
        self.update_progress(60, "Conciliando otros movimientos")
        conciliados_generales = pd.merge(
            libro_restante,
            bancario_restante,
            left_on=['Tipo', 'Importe'],
            right_on=['Tipo', 'Importe'],
            how='inner',
            suffixes=('_libro', '_banco')
        )
        conciliados_generales['Estado'] = 'Conciliado'
        
        # Consolidar resultados
        self.update_progress(80, "Finalizando conciliación")
        conciliados = pd.concat([conciliados_cheques, conciliados_generales])
        
        # Identificar pendientes y no conciliados
        libro_restante = libro_restante[~libro_restante.index.isin(conciliados_generales.index)]
        bancario_restante = bancario_restante[~bancario_restante.index.isin(conciliados_generales.index)]
        
        libro_restante['Estado'] = 'Pendiente'
        bancario_restante['Estado'] = 'No Conciliado'
        
        # Agregar pendientes anteriores si existen
        if df_pendientes is not None:
            libro_restante = pd.concat([libro_restante, df_pendientes])
        
        # Preparar resultados finales
        resultados = {
            'conciliados': conciliados,
            'pendientes': libro_restante,
            'no_conciliados': bancario_restante
        }
        
        self.update_progress(100, "Conciliación completada")
        return resultados
    
    def generate_excel_report(self, resultados):
        """Genera un archivo Excel con los resultados"""
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            resultados['conciliados'].to_excel(writer, sheet_name='CONCILIADOS', index=False)
            resultados['pendientes'].to_excel(writer, sheet_name='PENDIENTES', index=False)
            resultados['no_conciliados'].to_excel(writer, sheet_name='NO_CONCILIADOS', index=False)
        output.seek(0)
        return output