import argparse
from dca import run as run_dca

def main():
    parser = argparse.ArgumentParser(description="Crypto Trading Bot")

    parser.add_argument(
        "--strategy",
        type = str,
        required =True,
        help = "choose the strategy: (dca,...)"

    )
    parser.add_argument("--symbol", type= str)
    parser.add_argument("--quantity", type = float)
    parser.add_argument("--safety-orders", type = int)
    parser.add_argument("--deviation", type = float)

    args = parser.parse_args()

    if args.strategy.lower() == "dca":
        run_dca(symbol=args.symbol, quantity=args.quantity, no_safety_orders=args.safety_orders)
    else : 
        print(f"Strategy {args.strategy} doesnt exist ")
if __name__ == "__main__":
    main()

