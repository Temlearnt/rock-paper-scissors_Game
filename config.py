import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    # ============ SUPABASE ============
    SUPABASE_URL = os.getenv('SUPABASE_URL')
    SUPABASE_ANON_KEY = os.getenv('SUPABASE_ANON_KEY')
    SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    # ============ SERVER ============
    PORT = int(os.getenv('PORT', 3000))
    NODE_ENV = os.getenv('NODE_ENV', 'development')
    
    # ============ SECURITY ============
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG = os.getenv('DEBUG', 'True').lower() == 'true'
    
    # ============ VALIDATION ============
    @classmethod
    def validate(cls):
        """Validate required environment variables"""
        required = ['SUPABASE_URL', 'SUPABASE_ANON_KEY']
        missing = [key for key in required if not getattr(cls, key)]
        
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        
        print("✅ Configuration validated successfully")
        print(f"📡 Supabase URL: {cls.SUPABASE_URL}")
        print(f"🔑 Supabase ANON Key: {'✅ Set' if cls.SUPABASE_ANON_KEY else '❌ Missing'}")
        print(f"🔐 Supabase Service Role Key: {'✅ Set' if cls.SUPABASE_SERVICE_ROLE_KEY else '⚠️ Not set (optional)'}")
        print(f"🚀 Port: {cls.PORT}")
        print(f"🔧 Environment: {cls.NODE_ENV}")
        print(f"🐛 Debug: {cls.DEBUG}")

# ============ Singleton instance ============
config = Config()

# Auto-validate when imported
if __name__ != '__main__':
    try:
        config.validate()
    except ValueError as e:
        print(f"⚠️ {e}")
        print("Please check your .env file")