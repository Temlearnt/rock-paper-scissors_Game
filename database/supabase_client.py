# supabase_client.py
from supabase import create_client, Client
from config import config

class SupabaseClient:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SupabaseClient, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """Initialize Supabase client"""
        self.url = config.SUPABASE_URL
        self.anon_key = config.SUPABASE_ANON_KEY
        self.service_key = config.SUPABASE_SERVICE_ROLE_KEY
        
        # Public client (with ANON key)
        self.client = create_client(self.url, self.anon_key)
        
        # Admin client (with SERVICE ROLE key) - optional
        if self.service_key:
            self.admin_client = create_client(self.url, self.service_key)
        else:
            self.admin_client = None
            
        print("✅ Supabase client initialized")
    
    def get_client(self, admin=False):
        """Get Supabase client"""
        if admin and self.admin_client:
            return self.admin_client
        return self.client

# Singleton instance
supabase = SupabaseClient()