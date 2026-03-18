import logging
import pandas as pd
from func.common_mcp import error_log


logger = logging.getLogger(__name__)


def return_in_df(ic, config, result):
    df = pd.DataFrame()
    funcname = "return_in_df"
    try:
        # If result is already a DataFrame, just return it
        if isinstance(result, pd.DataFrame):
            ic("Input is already a DataFrame, returning as-is")
            return result

        # Check if result is not None and is a dictionary
        if result is not None and isinstance(result, dict):
            # Check if it has the 'data' key with nested structure
            if "data" in result and isinstance(result["data"], dict):
                data_dict = result["data"]

                if "columns" in data_dict and "rows" in data_dict:
                    columns = data_dict["columns"]
                    rows = data_dict["rows"]

                    df = pd.DataFrame(rows, columns=columns)
                    ic(f"Created DataFrame with shape: {df.shape}")
                    return df

            # Also handle if 'data' directly contains columns and rows (legacy format)
            elif "columns" in result and "rows" in result:
                columns = result["columns"]
                rows = result["rows"]

                df = pd.DataFrame(rows, columns=columns)
                ic(f"Created DataFrame (legacy format) with shape: {df.shape}")
                return df

    except Exception as e:
        print(f"Error in return_in_df: {e}")
        ic(f"Error in return_in_df: {e}")
        error_log(ic, config, funcname, str(e))

    ic("Returning empty DataFrame")
    return df
