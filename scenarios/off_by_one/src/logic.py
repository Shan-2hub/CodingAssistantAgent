def page_items(items, page, page_size):
    start = page * page_size
    end = (page + 1) * page_size
    return items[start:end + 1]
