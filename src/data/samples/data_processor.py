def average(values):
    if not values:
        raise ValueError("Empty list")

    return sum(values) / len(values)