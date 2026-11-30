"""Business identity shared by persistence, import and exports."""
SYSTEMS = {'settlement': '结算', 'investment': '投资审核'}


def system_of(state):
    return state.get('business_system', 'settlement')


def system_label(state):
    return SYSTEMS[system_of(state)]
