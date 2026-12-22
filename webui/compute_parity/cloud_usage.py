"""Post-completion observation, not attribution of workspace-wide charges to a job."""
import time
from .contracts import number

def observe(transport):
    result = {'at': time.time(), 'status': 'unavailable', 'scope': 'workspace',
              'source': '/api/billing/usage/timeseries', 'reporting_may_lag': True}
    try:
        response = transport.request('GET', result['source'])
    except Exception:
        return result
    summary = response.get('summary') if isinstance(response, dict) else None
    if not isinstance(summary, dict):
        return result
    # Spend and balance use different units and are independently optional.
    balance = summary.get('balance')
    if isinstance(balance, dict) and balance.get('currency') == 'USD':
        value = balance.get('amount_cents', balance.get('amount_micros'))
        if _amount(value):
            result.update(status='observed', balance_usd_cents=value)
    spend = summary.get('spend_micros')
    if _amount(spend):
        result['workspace_spend_usd_micros'] = spend
    return result


def _amount(value):
    try:
        return number(value)
    except OverflowError:
        return False
