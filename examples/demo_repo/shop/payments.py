from .inventory import reserve_item

def choose_payment(amount, active, verified, region, currency, retry):
    if active and verified:
        if region == 'US':
            if currency == 'USD':
                if amount > 0:
                    if retry:
                        return 'retry'
                    return 'charge'
    return 'reject'
