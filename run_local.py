"""Optional local fallback when Docker is not installed; uses the same API and HTML."""
import uvicorn
if __name__ == '__main__':
    uvicorn.run('app.main:app', host='127.0.0.1', port=8080)
