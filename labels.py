"""Business-facing names shown on screen. Stored values, data and CSV exports keep the original names."""

MODEL_NAMES = {'4-Week Moving Average Baseline': '4-Week Average (baseline)'}
OBJECTIVES = {
    'Minimize Total Operating Cost': 'Minimize Total Operating Cost',
    'Maximize Fill Rate': 'Maximize Demand Filled',
    'Balanced (Pareto)': 'Balanced (best trade-off)',
}


def model_name(model):
    return MODEL_NAMES.get(model, model)


def objective_name(objective):
    return OBJECTIVES.get(objective, objective)
