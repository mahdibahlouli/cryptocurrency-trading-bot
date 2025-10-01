import time
import pandas as pd
from colorama import Fore, Style
from bot import market_order, calc_dev, calc_total_profit, sell_all

def run(symbol="BTCUSDT", quantity=0.001, no_safety_orders=5):

    df1 = pd.DataFrame(columns=["price", "qty", "usd_value"])

    order = market_order(symbol, "BUY", quantity)
    df1.loc[0, "price"] = float(order[0]["price"])
    df1.loc[0, "qty"] = float(order[0]["qty"])
    df1.loc[0, "usd_value"] = df1.loc[0, "price"] * df1.loc[0, "qty"]

    curr_no_safety_orders = 0
    multiplied_quantity = quantity * 2
    deviation = -0.1   
    next_price_level = deviation

    while True:
        dev = calc_dev(symbol, df1)
        pct_profit, total_value = calc_total_profit(symbol, df1)
        usd_profit = (pct_profit / 100) * total_value

        print(
            Fore.CYAN
            + f"\n[INFO] Current deviation: {dev:.4f}% | "
            + f"Total profit: {pct_profit:.4f}% (${usd_profit:.2f})"
        )
        print(Style.BRIGHT + df1.to_string(index=False))

        total_usd = df1["usd_value"].sum()
        print(Fore.MAGENTA + f"[PORTFOLIO] Total position value: ${total_usd:.2f}\n")

        if dev <= next_price_level:
            if curr_no_safety_orders < no_safety_orders:
                try:
                    x = market_order(symbol, "BUY", multiplied_quantity)
                    new_row = {
                        "price": float(x[0]["price"]),
                        "qty": float(x[0]["qty"]),
                        "usd_value": float(x[0]["price"]) * float(x[0]["qty"])
                    }
                    df1 = pd.concat([df1, pd.DataFrame([new_row])], ignore_index=True)
                except Exception as e:
                    print(Fore.RED + f"[ERROR] Failed to place safety order: {e}")

                curr_no_safety_orders += 1
                multiplied_quantity *= 2
                deviation *= 2
                next_price_level = deviation

                print(
                    Fore.YELLOW
                    + f"[SAFETY ORDER] Count: {curr_no_safety_orders} | "
                    + f"Next qty: {multiplied_quantity} | Next level: {next_price_level}%"
                )

        if pct_profit >= 1:
            sell_all(symbol, df1)
            print(
                Fore.MAGENTA
                + f"[EXIT] Sold all because profit reached {pct_profit:.2f}% (${usd_profit:.2f})"
            )
            break

        time.sleep(2)

