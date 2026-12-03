from waitress import serve
import os
from social import create_app

if __name__ == "__main__":
    serve(create_app(), host=os.getenv("SOCIAL_HOST", "127.0.0.1"),
          port=int(os.getenv("PORT", "8080")))

