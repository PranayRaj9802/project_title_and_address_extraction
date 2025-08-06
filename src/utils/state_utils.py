from config.settings import us_states

def normalize_state_name(state: str) -> str:
    """
    Converts a 2-letter state code to its full name.
    Handles uppercase/lowercase inputs and returns the correctly cased full name.
    """
    state_cleaned = state.strip().upper()
    if state_cleaned in us_states:
        return us_states[state_cleaned]
    
    for full_name in us_states.values():
        if state.strip().lower() == full_name.lower():
            return full_name
    
    return state  # fallback: return as-is
