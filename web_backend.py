import asyncio
import uvicorn
import json
from datetime import datetime
from typing import Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
from bot import get_balance, get_price, market_order, calc_dev, calc_total_profit, sell_all
import threading
import time

app = FastAPI(title="Crypto Bot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

bot_running = False
bot_data = {
    "status": "stopped",
    "symbol": "",
    "quantity": 0,
    "safety_orders": 0,
    "deviation": 0,
    "portfolio": pd.DataFrame(columns=["price", "qty", "usd_value"]),
    "current_deviation": 0,
    "total_profit_pct": 0,
    "total_profit_usd": 0,
    "total_value": 0
}

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except:
                self.active_connections.remove(connection)

manager = ConnectionManager()

class BotConfig(BaseModel):
    symbol: str
    quantity: float
    safety_orders: int
    deviation: float

class BotResponse(BaseModel):
    status: str
    message: str
    data: Optional[Dict] = None

@app.get("/")
async def root():
    return {"message":"Crypto Bot API is running"}

@app.get("/status")
async def get_status():
    return {
        "bot_running": bot_running,
        "bot_data": {
            "status": bot_data["status"],
            "symbol": bot_data["symbol"],
            "current_deviation": bot_data["current_deviation"],
            "total_profit_pct": bot_data["total_profit_pct"],
            "total_profit_usd": bot_data["total_profit_usd"],
            "total_value": bot_data["total_value"],
            "portfolio": bot_data["portfolio"].to_dict('records')
        }
    }

@app.get("/balance")
async def get_balance_endpoint():
    try:
        balance = get_balance()
        return {"success": True, "balance": balance.to_dict("records")}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.get("/price/{symbol}")
async def get_price_endpoint(symbol: str):
    try:
        price = get_price(symbol)
        return {"success": True, "symbol": symbol, "price": price}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/start-bot")
async def start_bot(config: BotConfig):
    global bot_running, bot_data
    
    if bot_running:
        return BotResponse(status="error", message="Bot is already running")
    
    try:
        bot_data.update({
            "status": "starting",
            "symbol": config.symbol,
            "quantity": config.quantity,
            "safety_orders": config.safety_orders,
            "deviation": config.deviation,
            "portfolio": pd.DataFrame(columns=["price", "qty", "usd_value"])
        })
        
        bot_thread = threading.Thread(
            target=run_bot_background,
            args=(config.symbol, config.quantity, config.safety_orders, config.deviation)
        )
        bot_thread.daemon = True
        bot_thread.start()
        
        bot_running = True
        return BotResponse(status="success", message="Bot started successfully")
        
    except Exception as e:
        return BotResponse(status="error", message=f"Bot failed to start: {str(e)}")

@app.post("/stop-bot")
async def stop_bot():
    global bot_running, bot_data
    
    if not bot_running:
        return BotResponse(status="error", message="Bot is not running")
    
    try:
        bot_running = False
        bot_data["status"] = "stopped"
        return BotResponse(status="success", message="Bot stopped successfully")
    except Exception as e:
        return BotResponse(status="error", message=f"Bot failed to stop: {str(e)}")

@app.post("/sell-all")
async def sell_all_endpoint():
    global bot_data
    
    if not bot_running:
        return BotResponse(status="error", message="Bot is not running")
    
    try:
        if bot_data["portfolio"].empty:
            return BotResponse(status="error", message="No positions to sell")
        
        result = sell_all(bot_data["symbol"], bot_data["portfolio"])
        bot_data["portfolio"] = pd.DataFrame(columns=["price", "qty", "usd_value"])
        return BotResponse(status="success", message="All positions sold successfully")
        
    except Exception as e:
        return BotResponse(status="error", message=f"Failed to sell positions: {str(e)}")

def run_bot_background(symbol, quantity, safety_orders, deviation):
    global bot_data, bot_running
    
    try:
        order = market_order(symbol, "BUY", quantity)
        new_row = {
            "price": float(order[0]["price"]),
            "qty": float(order[0]["qty"]),
            "usd_value": float(order[0]["price"]) * float(order[0]["qty"])
        }
        bot_data["portfolio"] = pd.concat([bot_data["portfolio"], pd.DataFrame([new_row])], ignore_index=True)
        
        bot_data["status"] = "running"
        curr_no_safety_orders = 0
        multiplied_quantity = quantity * 2
        next_price_level = deviation
        
        while bot_running:
            dev = calc_dev(symbol, bot_data["portfolio"])
            pct_profit, total_value = calc_total_profit(symbol, bot_data["portfolio"])
            usd_profit = (pct_profit / 100) * total_value
            
            bot_data.update({
                "current_deviation": dev,
                "total_profit_pct": pct_profit,
                "total_profit_usd": usd_profit,
                "total_value": total_value
            })
            if dev <= next_price_level and curr_no_safety_orders < safety_orders:
                try:
                    x = market_order(symbol, "BUY", multiplied_quantity)
                    new_row = {
                        "price": float(x[0]["price"]),
                        "qty": float(x[0]["qty"]),
                        "usd_value": float(x[0]["price"]) * float(x[0]["qty"])
                    }
                    bot_data["portfolio"] = pd.concat([bot_data["portfolio"], pd.DataFrame([new_row])], ignore_index=True)
                    
                    curr_no_safety_orders += 1
                    multiplied_quantity *= 2
                    deviation *= 2
                    next_price_level = deviation
                    
                except Exception as e:
                    print(f"Failed to place safety order: {e}")
            
            if pct_profit >= 1:
                sell_all(symbol, bot_data["portfolio"])
                bot_data["portfolio"] = pd.DataFrame(columns=["price", "qty", "usd_value"])
                bot_data["status"] = "completed"
                break
            
            time.sleep(2)
            
    except Exception as e:
        bot_data["status"] = "error"
        print(f"Bot error: {e}")
    finally:
        bot_running = False

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.send_text(json.dumps({
                "type": "status",
                "data": {
                    "bot_running": bot_running,
                    "bot_data": {
                        "status": bot_data["status"],
                        "symbol": bot_data["symbol"],
                        "current_deviation": bot_data["current_deviation"],
                        "total_profit_pct": bot_data["total_profit_pct"],
                        "total_profit_usd": bot_data["total_profit_usd"],
                        "total_value": bot_data["total_value"],
                        "portfolio": bot_data["portfolio"].to_dict('records')
                    }
                }
            }))
            await asyncio.sleep(1)
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port = 8000)
