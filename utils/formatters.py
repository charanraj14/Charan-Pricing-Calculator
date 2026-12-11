def format_currency(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = 0.0
    return f"₹{number:,.2f}"
