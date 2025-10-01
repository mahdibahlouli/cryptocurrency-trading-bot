import os
import time
import pandas as pd
from dotenv import load_dotenv
from binance.client import Client
from colorama import Fore, Style, init

init(autoreset=True)
load_dotenv()

api_key = os.getenv("BINANCE_API_KEY")
secret_key = os.getenv("BINANCE_SECRET_KEY")

client = Client(api_key, secret_key, tld="com", testnet=True)

def get_balance():
    account_details = client.get_account()
    balance_df = pd.DataFrame(account_details["balances"])
    print(balance_df)

def get_price(ticker):
    price = client.get_symbol_ticker(symbol=ticker)
    return float(price["price"])

def market_order(symbol, type, quantity):
    if type == "BUY":
        order = client.create_order(
            symbol=symbol,
            quantity=quantity,
            side=Client.SIDE_BUY,
            type=Client.ORDER_TYPE_MARKET
        )
        print(Fore.GREEN + f"[BUY] {quantity} {symbol} @ {order['fills'][0]['price']}")
        return order["fills"]

    if type == "SELL":
        order = client.create_order(
            symbol=symbol,
            quantity=quantity,
            side=Client.SIDE_SELL,
            type=Client.ORDER_TYPE_MARKET
        )
        print(Fore.RED + f"[SELL] {quantity} {symbol} @ {order['fills'][0]['price']}")
        return order["fills"]

def calc_dev(symbol, df):
    curr_price = get_price(symbol)
    init_price = float(df.loc[0, "price"])
    pct_change = ((curr_price - init_price) / init_price) * 100
    return pct_change

def calc_total_profit(symbol, df):
    total_profit = 0
    total_value = 0
    curr_price = get_price(symbol)

    for index in df.index:
        initial_value = float(df.loc[index, "price"] * df.loc[index, "qty"])
        current_value = curr_price * float(df.loc[index, "qty"])
        profit = current_value - initial_value
        total_profit += profit
        total_value += initial_value

    pct = (total_profit / total_value) * 100
    return pct, total_value

def sell_all(symbol, df):
    quantity = df["qty"].sum()
    market_order(symbol, "SELL", quantity)
    return "Success"

