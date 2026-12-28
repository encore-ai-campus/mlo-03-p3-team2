import uvicorn

from admin.application import create_app

PORT = 8100
app = create_app()

if __name__ == "__main__":
    uvicorn.run("admin.main:app", host="127.0.0.1", port=PORT)
