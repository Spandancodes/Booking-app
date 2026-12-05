from fastapi.responses import JSONResponse
def error(status,code,message):
    return JSONResponse(status_code=status,content={"error":{"code":code,"message":message}})
