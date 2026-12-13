"""Bounded sensitivity tests. Only local code can map an action to a widget or value."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Change:
    index: int
    key: str
    label: str
    old: float
    new: float

    def display(self, value):
        if self.index == 3:
            return f'{value} week' + ('s' if value != 1 else '')
        if self.index == 7:
            return f'${value:,.2f}/week'
        return f'{value:.2f}×'

    @property
    def description(self):
        return f'{self.label} from {self.display(self.old)} to {self.display(self.new)}'

    def apply(self, parameters):
        if parameters[self.index] != self.old:
            raise ValueError('Inputs changed. Review the current plan before testing.')
        values = list(parameters)
        values[self.index] = self.new
        return tuple(values)


def options(parameters, other=None):
    """One operational change per test. Never change a cost rate to create a cheaper result."""
    choices = {}

    def add(code, index, key, name, new):
        old = parameters[index]
        new = int(new) if index == 3 else round(new, 2)
        if new < 0 or not math.isfinite(new) or abs(new - old) < .005:
            return
        change = Change(index, key, name, old, new)
        if (other is None or change.apply(parameters) != other) and change not in choices.values():
            choices[code] = change

    fixed = parameters[7] is not None
    idx, key, label = ((7, 'budget_fixed', 'Weekly budget') if fixed else
                       (4, 'budget_multiplier', 'Budget multiplier'))
    amount = parameters[idx]
    if other is not None and (other[7] is not None) == fixed and other[idx] != amount:
        midpoint = (other[idx] + amount) / 2
        if min(amount, other[idx]) < round(midpoint, 2) < max(amount, other[idx]):
            add('middle_budget', idx, key, label, midpoint)
    if 'middle_budget' not in choices:
        delta = amount * .1 if fixed else .10
        if amount > delta:
            add('reduce_budget', idx, key, label, amount - delta)
        if delta:
            add('raise_budget', idx, key, label, amount + delta)
    for step, code in [(-.25, 'reduce_stock'), (.25, 'raise_stock')]:
        add(code, 2, 'current_inventory', 'Initial stock', parameters[2] + step)
    for step, code in [(-1, 'shorter_lead'), (1, 'longer_lead')]:
        if 1 <= parameters[3] + step <= 3:
            add(code, 3, 'lead_time_weekly', 'Lead time', parameters[3] + step)
    return choices


def trial_rows(before, after, model):
    """Compare identical forecasting methods even if the overall recommendation switches."""
    def values(sim):
        row = sim['result'].set_index('Model').loc[model]
        plans = sim['plans']
        return (row.Total_Simulated_Cost, row.Fill_Rate * 100, row.Holding_Cost,
                row.Lost_Sales_Penalty, plans.loc[plans.Model.eq(model), 'Estimated_Purchase_Cost'].sum(),
                row.Final_Inventory_Value)
    labels = ['Operating cost', 'Demand filled', 'Holding cost', 'Unfilled-unit cost',
              'Purchase spend', 'Ending stock value']
    return [(name, a, b, b-a) for name, a, b in zip(labels, values(before), values(after))]
