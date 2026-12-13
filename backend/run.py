from pathlib import Path
import os
import uvicorn

if __name__ == "__main__":
    # Đảm bảo thư mục làm việc luôn là backend
    os.chdir(Path(__file__).resolve().parent)

    # Khởi động FastAPI thông qua Uvicorn
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )