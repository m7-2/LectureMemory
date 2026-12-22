# Database Configuration

if IS_RAILWAY:

    DATABASES = {

        # Production PostgreSQL Database
        'default': dj_database_url.parse(
            os.environ["DATABASE_URL"],
            conn_max_age=60,
            conn_health_checks=True,
        ),

        # Original SQLite Database for Demo Data
        'demo_source': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        },

    }

else:

    # Local SQLite Database

    DATABASES = {

        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }

    }