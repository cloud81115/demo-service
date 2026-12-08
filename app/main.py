from fastapi import FastAPI

from app.routers import customers, orders

app = FastAPI(title="Demo Order Service")
app.include_router(customers.router)
app.include_router(orders.router)
