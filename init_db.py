from app import create_app, db
from app.models import User

app = create_app()

def init_db():
    with app.app_context():
        db.create_all()
        
        # Crear usuario admin si no existe
        if not User.query.filter_by(email='admin@example.com').first():
            admin = User(
                email='admin@example.com',
                name='Administrador'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
        
        print("Base de datos inicializada!")

if __name__ == '__main__':
    init_db()