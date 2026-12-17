import numpy as np
import pandas as pd
import os
import datetime as dt
from docling.document_converter import DocumentConverter

# encapusulate Vanguard transaction report particulars
vanguard_transaction_config = {
    'top_rows_to_skip': 3,
    'last_rows_to_skip': 6,
    'first_roth_statement': '2020-10-31',
    'first_trad_statement': '2023-08-31',
    # column names from original file that are date-related or need to be dropped
    'date_cols': ["Settlement date", "Trade date"],
    'drop_cols': ['Account type', 'Trade date'],
    # original column names that need will be renamed
    'rename_cols': {
                      'Transaction type': 'Type',
                      'Commission & fees**': 'Fees',
                      'Settlement date': 'Date'
                   }
}

# encapusulate Vanguard statement report particulars
vanguard_statement_config = {
    'keep_cols_fixed': ['Symbol', 'Name', 'Quantity'],
    'keep_cols_prefix': ['Price on', 'Balance on'] # drop Balance on <prior month>
}

# encapusulate Schwab statement particulars ----> TODO
schwab_statement_config = {
    'top_rows_to_skip': 0,
    'last_rows_to_skip': 0,
    'date_cols': ["", ""],
    'drop_cols': ['', '', ''],
    'rename_cols': {
                      'k1': 'v1',
                      'k2': 'v2',
                      'k3': 'v3'
                   }
}

# encapusulate Schwab transaction report particulars ----> TODO
schwab_transactions_config = {
    'keep_cols_fixed': ['Symbol', 'Name', 'Quantity'],
    'keep_cols_prefix': ['Price on', 'Balance on'] # drop Balance on <prior month>
}

def read_txns(statement_path, statement_sheet,
              top_rows_to_skip, last_rows_to_skip,
              date_cols, drop_cols, rename_cols):
    """ Reads an investment transaction report stored in an Excel file and
    returns it as a pandas dataframe. This function is intended to be called by
    another function that is focused on reading transactions from a specific 
    broker (e.g. Vanguard or Schwab)
    
    Args:
        statement_path (str): path to the xlsx statement file to be read in
        statement_sheet (str): sheet name in the xlsx file containing the data
        top_rows_to_skip (int): number of rows at the beginnning of the file to
            skip during the read
        last_rows_to_skip (int): number of rows at the end of the file to skip
            during the read
        date_cols (list(str)): list of columns names that are dates
        drop_cols (list(str)): list of columns names that need to be dropped
        rename_cols (dict): dict with keys that are column names that need to be
            renamed and values that are the new names for these columns
    
    Return:
        Pandas dataframe of the read in file
    
    """
    df_stmt = pd.read_excel(io=statement_path,
                            sheet_name=statement_sheet,
                            skiprows = top_rows_to_skip,
                            parse_dates=date_cols,
                            skipfooter = last_rows_to_skip)
    
    df_stmt.drop(columns=drop_cols, inplace=True)
    df_stmt.rename(columns=rename_cols, inplace=True)
    
    return df_stmt


def read_vanguard_txns(
    statement_path, statement_sheet,
    top_rows_to_skip = vanguard_transaction_config['top_rows_to_skip'],
    last_rows_to_skip = vanguard_transaction_config['last_rows_to_skip'],
    date_cols = vanguard_transaction_config['date_cols'],
    drop_cols = vanguard_transaction_config['drop_cols'],
    rename_cols = vanguard_transaction_config['rename_cols']):
    """ Read a Vanguard transactions report saved as an Excel file
    
    
    Args:
        statement_path (str): path to the xlsx statement file to be read in
        statement_sheet (str): sheet name in the xlsx file containing the data
        top_rows_to_skip (int): number of rows at the beginnning of the file to
            skip during the read
        last_rows_to_skip (int): number of rows at the end of the file to skip
            during the read
        date_cols (list(str)): list of columns names that are dates
        drop_cols (list(str)): list of columns names that need to be dropped
        rename_cols (dict): dict with keys that are column names that need to be
            renamed and values that are the new names for these columns
    
    Return:
        Pandas dataframe of the read in file with all the columns specified in
        drop_cols removed and columns renamed as specified in rename_cols. Only
        the columns in date_cols are guaranteed to be the proper dtype.
    
    """
    df_vang = read_txns(statement_path, statement_sheet,
                        top_rows_to_skip, last_rows_to_skip,
                        date_cols, drop_cols, rename_cols)
    
    return df_vang


def set_col_dtypes(df, config_dict,
                   problem_cols={
                                 "Price": [("$", ""),
                                           (",", "")],
                                 "Fees": [("Free", "0.00"),
                                          ("$", ""),
                                          (",", "")],
                                 "Amount": [("$", ""),
                                            (",", "")]
                                }):
    """ Converts the columns in df to the proper dtypes and cleans up problematic
    columns (e.g. Fees in the Vanguard reports).
    
    Args:
        df:
        
        config_dict (dict): keys are all the column names in df to keep and the
            values are the dtypes for each column.
        problem_cols (dict): keys are the columns with problematic values and the
            values are list of 2-tuples where the first value is the problem value
            and the second value is what that value should be replaced by.
    
    
    """
    keep_cols = list(config_dict.keys())
    columns_from_df = list(df.columns)
    problem_columns = list(problem_cols.keys())
    for col in columns_from_df:
        # drop columns that aren't asked for
        if col in keep_cols:
        
            if config_dict[col] is None:
                # remove k, v from the dict so we can use it for dtype convert
                config_dict.pop(col)
                # print(f"removed {col} column from config_dict")
                # print(f"remaining config_dict: {config_dict}")
                continue  # don't need to convert this column
            
            if col in problem_columns:
                # fix the problem values within each column
                for prob_vals in problem_cols[col]:
                    if df[col].dtype == 'str':
                        # remove currency symbols that my be present
                        print(f"replacing {prob_vals[0]} with {prob_vals[1]} in {col} column")
                        df[col] = df[col].str.replace(prob_vals[0], prob_vals[1])
                    else:
                        raise TypeError("Problem value was not a string! EXITING")
                        return None
                # replace the nans with zeros
                for prob_vals in problem_cols[col]:
                    df.loc[df[col].isna(), col] = '0.00'
                continue
        else:
            # drop unneeded column
            df.drop(columns=[col], inplace=True)
    
    # convert column to proper type after everything is cleaned up
    # print(f"using this config_dict for conversion: {config_dict}")
    df = df.astype(config_dict)
    
    return df


def sort_same_date_by(df=None, date_col='Date', by_col='Type', by_order_dict=None,
                      keep_order_col=True, by_order_asc=True):
    """ Sorts a dataframe by date_col primary and by by_col secondarily where the
    secondary sort key (by_col) order is specified by the by_order_dict.
     
    Args:
        df (pandas dataframe): Dataframe holding all transactions for a specific
            holding (e.g. VMFXX or VDIGX)
        date_col (str): name of column containing the date
        by_col (str): name of column containing the type of transaction
        by_order_dict (dict): specifies how the by_col column should be sorted.
            Keys are the unique values in the by_col column.
            Values ints specifying the order in which the secondary sort should
            be done.
    
    Returns:
        df (pandas dataframe): a cleaned Dataframe as described above
    
    """
    if (df is not None): # and (by_order_dict is not None):
        df_sorted = df.copy()
        # create custom sort order column to sort within same dates
        df_sorted['type_order'] = df_sorted[by_col].map(by_order_dict)
        if by_order_asc:
            df_sorted = df_sorted.sort_values(by=[date_col, 'type_order'],
                                              ascending=True)
        else:
            df_sorted = df_sorted.sort_values(by=[date_col, 'type_order'],
                                              ascending=False)
        if not keep_order_col:
            df_sorted.drop(columns=['type_order'], inplace=True)
    else:
        raise Exception("sort_same_date_by: Missing df, or/and by_order_dict - EXITING")

    return df_sorted


def get_clean_account(df=None, config={}, unit_price_col=False, sort_same_day={}):
    """ Performs the following cleaning steps to df which are described in the
    notebook: Replace spaces with _ in date column names, replace `NaN`s in
    `Symbol` column with `CASH` if value in `Name` column is *CASH*, set `Price`
    column values to 1.00 for cash and money market mutual funds such as VMFXX,
    and replace `NaN`s in `Note` column with empty strings
    
    Args:
        df (pandas dataframe): Dataframe holding all transactions the entire
            account (e.g. Roth or Traditional IRA)
        config (dict): dictionary specifying key features needed to properly clean
            df. Expected keys: 'symbol_col', 'symbol_filter', 'fund_name_col',
                               'quantity_col', 'price_col', 'fees_col',
                               'amount_col', and 'notes_col'
        unit_price_col (bool): If True, sets all the values in the price_col to
            1.00 and the values in the quantity_col to the value of the Amount
            column which is useful for money market and cash accounts
        sort_same_day (dict):
    
    Returns:
        df (pandas dataframe): a cleaned Dataframe as described above
    
    
    """
    # filter for specified account
    df_acc = df.loc[df[config['symbol_col']] == config['symbol_filter'], :].copy()
    # if share price is always $1 like money market or cash, fill in mising values
    # and set the amount = quantity
    if unit_price_col:
        # convert_to_float(df, col_to_convert, keep_nan=True):
        df_acc = convert_to_float(df_acc, config['price_col'][0])
        # df_acc[config['price_col'][0]].astype(config['price_col'][1])
        df_acc.loc[df_acc[config['symbol_col']] == config['symbol_filter'],
            [config['price_col']]] = 1.00
        # for accounts with unit price: amount = quantity
        df_acc = convert_to_float(df_acc, config['quantity_col'][0])
        # print(f"Quantity column is dtype {df_acc[config['quantity_col'][0]]}")
        # df_acc = convert_to_float(df_acc, config['amount_col'][0])
        # print(f"Amount column is dtype {df_acc[config['amount_col'][0]]}")
        df_acc.loc[df_acc[config['symbol_col']] == config['symbol_filter'],
            [config['quantity_col'][0]]] = df_acc[config['amount_col'][0]]
    
    if len(sort_same_day) > 0:
        df_acc = sort_same_date_by(df=df_acc,
                                   date_col=sort_same_day['date_col'],
                                   by_col=sort_same_day['by_col'],
                                   by_order_dict=sort_same_day['order_dict'],
                                   keep_order_col=sort_same_day['keep_order_col'],
                                   by_order_asc=sort_same_day['by_order_asc'])
    
    return df_acc


def parse_pdf_statement(statement_path, output_path):
    """ Parses a pdf investment statement and writes to a markdown file
    
    Precondition: docling package must be installed
    
    """
    converter = DocumentConverter()
    # create a docling object
    docling_obj = converter.convert(statement_path)
    # Export to markdown
    markdown_content = docling_obj.document.export_to_markdown()
    # Save to file
    with open(output_path, "w") as f:
        f.write(markdown_content)
        
    # print(f"Successfully converted {statement_path} to {output_path}")
    
    return True


def md_to_string_rows(md_file_lines=[],
                      cols_to_keep=['Symbol', 'Price on'],
                      remove_chars=['$', ',']):
    """ Converts a list of strings from a markdown file to a list of strings

    Args:
        md_file_lines list(str): list of strings where each element is a complete
        line from the markdown table

    Returns:
        list of strings that are lines of string values extracted from a markdown
        tablemd converted to csv

    """
    converted_lines = []
    
    for md_line in md_file_lines:
        converted_line = md_line.split('| ')
        # remove terminating | but specify all pipes to be sure
        converted_line[-1] = converted_line[-1].replace('|', '', count=-1)
        # remove empty first column, also makes header separator line empty - only one token!
        converted_line = converted_line[1:]
        for t, token in enumerate(converted_line):
            # remove problematic charaters from each table value
            for r in remove_chars:
                token = token.replace(r, '')
            # remove leading and trailing white space from each token
            cleaned_token = token.strip()
            converted_line[t] = cleaned_token

        # drops the md header separator line
        if len(converted_line) > 0:
            converted_lines.append(converted_line)
        
    return converted_lines


def get_on_date(file_name):
    """
    
    """
    # print(f"get_on_date: file_name = {file_name}")
    date_iso_string = file_name[:10]  # iso format: yyyy-mm-dd
    # print(f"get_on_date: date_iso_string = {date_iso_string}")
    date_dt = dt.datetime.strptime(date_iso_string, "%Y-%m-%d")
    date_mdy_string = date_dt.strftime("%m/%d/%Y")
    
    return date_iso_string, date_mdy_string


def convert_to_float(df, col_to_convert, keep_nan=True):
    """ Converts a Pandas dataframe column that is a currency or other floating 
    point value represented as a str/object (string) dtype into a float

    Args:
        df: pandas dataframe
        col_to_convert: object or str - name of the column to convert to float
                        keep_non: bool - True (default) keeps missing values as
                        NaNs. False converts missing values to 0

    Return:
    dataframe df with an updated col_to_convert column
    """
    # convert missing currency value to "0"
    if df[col_to_convert].isna().any() and df[col_to_convert].dtype == 'str':
        df.loc[df[col_to_convert].isna(), col_to_convert] = "0"
        # remove currency symbols that my be present
        df[col_to_convert] = df[col_to_convert].str.replace('$', "")
        # remove commas that may be present
        df[col_to_convert] = df[col_to_convert].str.replace(',', "")
        df[col_to_convert] = df[col_to_convert].astype(float)

    if keep_nan:
        df.loc[df[col_to_convert] == 0, col_to_convert] = np.nan

    return df


def row_lines_to_df(list_of_rows, keep_cols=[],
                    rename_cols={}, date_col=("Date", ""),
                    float_cols=[]):
    """ Converts a list of strings to a dataframe


    Args:
        list_of_rows: list of list(str) where each inner list holds values from a
            row in a dataframe. First list contains the headers of the dataframe
        keep_cols: list(str) columns from the list_of_rows to keep in the returned
            dataframe
        rename_cols: dict where keys are the original column names and values are
            the new values
        date_col: 2-tuple(str) date_col[0] = name of the date column in the
            returned dataframe
        convert_to_float: list(str) columns to convert to float type in the
            returned dataframe

    """
    # 
    dict_of_lists = {}
    # assume first row are column headers, each corrisponding list will contain values for that column
    col_headers = list_of_rows[0]
    
    # print(f"column headers: {col_headers}")
    header_value_count = len(col_headers)
    dict_of_lists = {h: [] for h in col_headers}  # col names are the keys
    
    # check data consistency: header column count = row items count while building
    # the dict which will become the returned dataframe
    for row in list_of_rows[1:]:  # first row are headers, start filling data
        row_value_count = len(row)
        if row_value_count != header_value_count:
            raise ValueError(f"header value count = {header_value_count} | row value count = {row_value_count}")
            sys.exit(1)
        else:
            for col, _ in enumerate(col_headers):
                # use index to ensure data alignment
                col_header = col_headers[col]
                dict_of_lists[col_header].append(row[col])
    
    # for k, v in dict_of_lists.items():
    #     print(f"column: {k} has {len(v)} values")
    
    df = pd.DataFrame(dict_of_lists)
    if len(date_col) == 2:  # date column and the fill value
        df[date_col[0]] = date_col[1]
    
    drop_cols = list(set(col_headers).difference(set(keep_cols)))
    # print(drop_cols)
    
    if len(drop_cols) > 0:
        # print(f"column headers: {col_headers}")
        # print(f"columns to keep: {keep_cols}")
        # print(f"columns to drop: {drop_cols}")
        df.drop(columns = drop_cols, inplace=True)
    
    # rename specified columns
    if len(rename_cols) > 0:
        # print(f"rename columns dict: {rename_cols}")
        df = df.rename(columns = rename_cols)
    
    # convert stringified numeric columns to float
    if len(float_cols) > 0:
        for float_col in float_cols:
            df = convert_to_float(df, float_col)
    
    return df


def price_position_pipeline(in_dir, out_path):
    """
    
    """
    # get list of md tables to read and process
    md_file_names = [file_name for file_name in os.listdir(in_dir)
                     if os.path.isfile(os.path.join(in_dir, file_name))]
    
    prices_balances_dfs = []
    
    for md_file_name in md_file_names:
        md_path = in_dir + '/' + md_file_name
        print(f"PROCESSING >>> {md_path} <<<")
        with open(md_path, 'r') as md_file:
            md_lines = md_file.readlines()
        # parse the row values for each line
        row_lines = md_to_string_rows(md_lines)
        # get EOM statement date in ISO and American formats
        on_date_iso, on_date_mdy = get_on_date(md_file_name)
        # create the price and balance column names we want capture
        price_on =  'Price on ' + on_date_mdy
        balance_on =  'Balance on ' + on_date_mdy
        # TODO decouple hard-coded config values
        df_price_balance = row_lines_to_df(
            list_of_rows = row_lines,
            keep_cols = ['Symbol', 'Name', 'Quantity', price_on, balance_on],
            rename_cols = {price_on: "Price", balance_on: "Balance"},
            date_col = ("Date", on_date_iso),  # parse from file name
            float_cols = ["Quantity", "Price", "Balance"]
        )
        # 
        # clean up the Name column >>> VANGUARD-specific TODO >>> generalize!
        name_junk_regex = r" Est\. ann.*$"
        df_price_balance['Name'] = df_price_balance['Name'].str.replace(name_junk_regex, "", regex=True)
        prices_balances_dfs.append(df_price_balance)
    
    # concat the df's to one big one
    df_prices_positions = pd.concat(prices_balances_dfs, ignore_index=True)
    
    # write out the result
    try:
        df_prices_positions.to_csv(path_or_buf=out_path,
                                   float_format='%.4f', index=False)
    except Exception as e:
        print("price_position_pipeline: writing result df failed! ")
        return None
    
    return df_prices_positions
    
    
def update_prices_positions(md_file_name, md_dir, output_path):
    """
    
    
    """
    md_table_path = md_dir + '/' + md_file_name
    
    print(f"PROCESSING >>> {md_table_path} <<<")
    
    # get the eom date in both ISO and American forms
    on_date_iso, on_date_mdy = get_on_date(md_file_name)
    
    # create the column name containing price and balance
    price_on =  'Price on ' + on_date_mdy
    balance_on =  'Balance on ' + on_date_mdy
    
     # read file line-by-line
    with open(md_table_path, 'r') as md_file:
        md_lines = md_file.readlines()
    
    # convert and clean up row data
    row_lines = md_to_string_rows(md_lines)
    
    # create df from the table lines - TODO parameterize hard-coded values
    df_update = row_lines_to_df(
        list_of_rows = row_lines,
        keep_cols = ['Symbol', 'Name', 'Quantity', price_on, balance_on],
        rename_cols = {price_on: "Price", balance_on: "Balance"},
        date_col = ("Date", on_date_iso),  # parsed from file name
        float_cols = ["Quantity", "Price", "Balance"]
    )
    
    # clean up the Name column
    name_junk_regex = r" Est\. ann.*$"
    df_update['Name'] = df_update['Name'].str.replace(name_junk_regex, "", regex=True)
    
    # read the file to be updated
    df_current = pd.read_csv(output_path)
    
    df_price_balance = pd.concat([df_current, df_update], ignore_index=True)
    
    df_price_balance.to_csv(path_or_buf=output_path,
                            float_format='%.4f', index=False)
    
    return df_price_balance


def fix_date_cols(df, date_col="Date", keep_first_n=10):
    """
    
    
    """
    # grab first n characters of date
    df[date_col] = df[date_col].str[:keep_first_n]
    # convert string date to datetime
    # df[date_col] = pd.to_datetime(df[date_col]).dt.date
    df[date_col] = pd.to_datetime(df[date_col])
    
    return df


def add_basis_change(df=None,
                     config={'col_name': 'basis_change',
                             'amount_col': "Amount",
                             'type_col': "Type",
                             'basis_increase_cols': ['Sweep in', 'Reinvestment'],
                             'basis_decrease_cols': ['Sweep out', 'Dividend']}):
    """ Adds a basis_change column indicating the accumulated amount invested in a
    stock or fund.
    
    Args:
        df (pandas dataframe): Dataframe holding all transactions for a specific
            account (ticker) of interest. df must have at least columns with names
            specified by the values of config['amount_col'] and config['type_col']
        config (dict): dictionary specifying key features needed calculate basis
            Expected KVs : 'col_name' (str) - name to use for the calculated basis
                                              column,
                           'amount_col' (str) - name of column in df containing
                                                transaction amounts,
                           'type_col' (str), - name of column in df containing
                                               transaction types,
                           'basis_increase_types' list(str) - list of transaction
                                                  type which increase the basis,
                           'basis_decrease_types' list(str) - list of transaction
                                                  type which decrease the basis,
    
    Returns:
        pandas dataframe with a Basis column added
    
    """
    def basis_change(change_type, add_types, sub_types, trans_amount):
        """ Calculates the change in the investment basis for a single transaction
        
        Args:
            change_type (str): column name holding the type of transaction used to
                determine whether the amount adds to or subtracts from the basis
            add_types list(str): list of transaction types which add to the basis
            sub_types list(str): list of transaction types which subtract from the basis
            trans_amount (float): amount of the transaction impacting the basis
            
        Returns:
            float value of the change in basis for a transaction
        
        """
        if change_type in add_types:
            basis_change_val = np.abs(trans_amount)
        elif change_type in sub_types:
            basis_change_val = -np.abs(trans_amount)
        else:
            basis_change_val = float(0)
            
        return basis_change_val
    
    df_basis = df.copy()
    # if df is missing or if any of the require config keys are missing,
    # flag the user and return None
    try:
        df is not None
        try:
            required_config_keys = {'col_name', 'amount_col', 'type_col',
                                    'basis_increase_cols', 'basis_decrease_cols'}
            if len(set(config.keys()).difference(required_config_keys)) == 0:
                df_basis['basis_change'] = \
                    df_basis.apply(lambda row:
                                         basis_change(
                                             row[config['type_col']],
                                             config['basis_increase_cols'],
                                             config['basis_decrease_cols'],
                                             row[config['amount_col']]
                                         ), axis=1
                                     )
        except LookupError:
            print("add_basis function: One or more configuration keys are missing!")
            return None
    except Exception as e:
        print("basis_change: no dataframe passed in, returning None")
        df_basis = None
    
    return df_basis


def add_position_change(df = None,
                        config =
                        {
                            'col_name': 'pos_change',
                            'quantity_col': "Quantity",
                            'type_col': "Type",
                            'pos_increase_cols': [],
                            'pos_decrease_cols': []
                        }):
    """ Adds a postion_change column indicating the accumulated shares invested in
    a stock or fund.
    
    Args:
        df (pandas dataframe): Dataframe holding all transactions for a specific
            account (ticker) of interest. df must have at least columns with names
            specified by the values of config['quantity_col'] and config['type_col']
        config (dict): dictionary specifying key features needed calculate basis
            Expected KVs : 'col_name' (str) - name to use for the calculated basis
                                              column,
                           'quantity_col' (str) - name of column in df containing
                                                  units or shares bought or sold,
                           'type_col' (str), - name of column in df containing
                                               transaction types,
                           'pos_increase_types' list(str) - list of transaction
                                                type which increase the position,
                           'pos_decrease_types' list(str) - list of transaction
                                                type which decrease the position,

    Returns:
        pandas dataframe with a position_change column added
    
    """
    def position_change(change_type, add_types, sub_types, quant_amount):
        """ Calculates change in the investment position for a single transaction
        
        Args:
            change_type (str): column name holding the type of transaction used to
                determine whether the amount adds to or subtracts from the position
            add_types list(str): list of transaction types which add to the position
            sub_types list(str): list of transaction types which subtract from the position
            quant_amount (float): number of units or shares bought or sold
            
        Returns:
            float value of the change in position for a transaction
        
        """
        if change_type in add_types:
            position_change_val = np.abs(quant_amount)
        elif change_type in sub_types:
            position_change_val = -np.abs(quant_amount)
        else:
            position_change_val = float(0)
            
        return position_change_val
    
    # if df is missing or if any of the require config keys are missing,
    # flag the user and return None
    df_pos = df.copy()
    print(f"add_position_change: shape of pass in df: {df_pos.shape}")
    try:
        required_config_keys = {'col_name', 'quantity_col', 'type_col',
                                'pos_increase_cols', 'pos_decrease_cols'}
        set_diff = set(config.keys()).difference(required_config_keys)
        if len(set_diff) == 0:
            df_pos[config['col_name']] = \
                df_pos.apply(lambda row:
                                    position_change(
                                        row[config['type_col']],
                                        config['pos_increase_cols'],
                                        config['pos_decrease_cols'],
                                        row[config['quantity_col']]
                                    ), axis=1
                             )
        else:
            print("add_position_change: config keys not the same as required")
            print(f"add_position_change - set diff: {set_diff}")
    except LookupError:
        print("add_position_change: " +
              "One or more configuration keys are missing!")
        return None
    
    if same_day_sorted:
        df_pos.reset_index(inplace=True, drop=True)
    
    return df_pos


def calc_value(df=None, config={"price_col": 'Price',
                                "position_col": 'Position',
                                "value_col": 'Value',
                                "round_down": True,
                                "round_to": 2,
                                "unit_price": False
                                }):
    """
    
    """
    
    if df is not None:
        df_value = df.copy()
    else:
        raise Exception("calc_value: No dataframe was defined. Exiting")
    
    if config["unit_price"]:
        df_value[config["value_col"]] = df_value[config["position_col"]]
    else:
        # calculate value based on transaction prices
        df_value[config["value_col"]] = df_value[config["position_col"]] * df_value[config["price_col"]]
        if config["round_down"]:
            # round down in the 3rd place like Vanguard does
            df_value[config["value_col"]] = \
                (np.floor(df_value[config["value_col"]] * 100) \
                 / 100).round(config["round_to"])
    
    return df_value


def single_row_per_statement(df, date_col='Date',
                             drop_cols=['Type', 'Quantity', '']):
    
    pass