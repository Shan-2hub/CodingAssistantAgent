def member_price(price, is_member):
    if is_member:
        return round(price * 0.95, 2)
    return round(price * 0.90, 2)
