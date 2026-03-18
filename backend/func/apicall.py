from func.common_mcp import caller_func, error_log
from AMQP import AMQP


async def getCurrentProcess(ic, config, LotNo):
    """
    Function to get Current Process from the database.
    """
    funcname = "getCurrentProcess"
    result = None

    try:
        columns = "NOC0047"
        table = "prass.PTS0001"
        condition = {"NOC0027": LotNo}

        result = await caller_func(
            ic=ic,
            config=config,
            table_name=table,
            columns=columns,
            condition=condition,
            mcp_server="prass",
        )

        # Parse the result to extract the NOC0047 value
        if result and "data" in result:
            data = result["data"]
            if data.get("row_count", 0) > 0 and "rows" in data:
                rows = data["rows"]
                columns = data.get("columns", [])

                # Create a dictionary with column names as keys
                if rows and len(rows) > 0:
                    row_dict = {columns[i]: rows[0][i] for i in range(len(columns))}
                    return row_dict

        # Return empty string if not found
        return ""

    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return None


async def getProcessNames(ic, config):
    """
    Function to get Process Names from the database.
    """
    funcname = "getProcessNames"
    result = None

    try:
        columns = "RTO0021"
        table = "eprass.RSP0023"

        result = await caller_func(
            ic=ic,
            config=config,
            table_name=table,
            columns=columns,
            mcp_server="eprass19c",
        )

        # Parse the result to extract process names
        if result and "data" in result:
            data = result["data"]
            if data.get("row_count", 0) > 0 and "rows" in data:
                rows = data["rows"]
                # Extract process names from rows
                process_names = [row[0] for row in rows if row[0]]
                return process_names

        # Return empty list if not found
        return []

    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return []


async def getInstructions(ic, config):
    """
    Function to get Instructions from the database.
    Fetches instructions with flag = 1 (active instructions)
    Returns process name and instruction text.
    """
    funcname = "getInstructions"
    result = None

    try:
        columns = "RTO0021, RTO0024"  # Process Name, Instruction
        table = "eprass.RTH0040"
        condition = {"CDC0068": "1"}  # Only get active instructions (flag = 1)

        result = await caller_func(
            ic=ic,
            config=config,
            table_name=table,
            columns=columns,
            condition=condition,
            mcp_server="eprass19c",
        )

        # Parse the result to extract instructions
        if result and "data" in result:
            data = result["data"]
            if data.get("row_count", 0) > 0 and "rows" in data:
                rows = data["rows"]
                # Create list of dictionaries with process name and instruction
                instructions = []
                for row in rows:
                    if (
                        row[0] and row[1]
                    ):  # Check if both process name and instruction exist
                        instructions.append(
                            {"process_name": row[0], "instruction": row[1]}
                        )
                return instructions

        # Return empty list if not found
        return []

    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return []


def insertLotInstruction(
    ic, config, process_name, instruction, payroll, flag, create_datetime
):
    """
    Function to insert lot instruction into the database via RabbitMQ.

    Args:
        ic: IceCream debug instance
        config: Configuration dictionary
        process_name: Process name (RTO0021)
        instruction: Instruction text (RTO0024)
        payroll: Employee payroll (CDC0145)
        flag: Status flag (CDC0068) - typically 'A' for Active
        create_datetime: Creation datetime (HID1000) - format 'YYYY/MM/DD HH24:MI:SS'

    Returns:
        bool: True if successfully sent to queue, False otherwise
    """
    funcname = "insertLotInstruction"

    try:
        # Get SQL from config
        sql = config.get("INSERT_LOT_INSTRUCTION")

        if not sql:
            error_msg = "INSERT_LOT_INSTRUCTION not found in config"
            ic(error_msg)
            error_log(ic, config, funcname, error_msg)
            return False

        # Prepare data as list of tuples (matching the bind variables :1, :2, :3, :4, :5)
        insertdata = [
            [
                process_name,  # :1 - RTO0021
                instruction,  # :2 - RTO0024
                payroll,  # :3 - CDC0145
                flag,  # :4 - CDC0068
                create_datetime,  # :5 - HID1000
            ]
        ]

        ic(f"Sending to RabbitMQ - SQL: {sql}")
        ic(f"Data: {insertdata}")

        # Initialize AMQP connection and send to queue
        connect = AMQP()
        connect.initializequeue()
        connect.send_pika_json(sql, insertdata)

        ic(f"Successfully sent lot instruction to RabbitMQ queue")
        return True

    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return False


def deleteLotInstruction(ic, config, instruction, process_name, modified_datetime):
    """
    Function to 'delete' (flag as deleted) lot instruction in the database via RabbitMQ.
    Actually performs an UPDATE to set CDC0068 = 2 (deleted flag)

    Args:
        ic: IceCream debug instance
        config: Configuration dictionary
        instruction: Instruction text (RTO0024) - used in WHERE clause
        process_name: Process name (RTO0021) - used in WHERE clause
        modified_datetime: Modified datetime (HID0006) - format 'YYYY/MM/DD HH24:MI:SS'

    Returns:
        bool: True if successfully sent to queue, False otherwise
    """
    funcname = "deleteLotInstruction"

    try:
        # Get SQL from config
        sql = config.get("DELETE_LOT_INSTRUCTION")

        if not sql:
            error_msg = "DELETE_LOT_INSTRUCTION not found in config"
            ic(error_msg)
            error_log(ic, config, funcname, error_msg)
            return False

        # Prepare data as list of tuples (matching the bind variables :1, :2, :3, :4)
        updatedata = [
            [
                "2",  # :1 - CDC0068 (flag = 2 for deleted)
                modified_datetime,  # :2 - HID0006
                instruction,  # :3 - RTO0024 (WHERE clause)
                process_name,  # :4 - RTO0021 (WHERE clause)
            ]
        ]

        ic(f"Sending to RabbitMQ - SQL: {sql}")
        ic(f"Data: {updatedata}")

        # Initialize AMQP connection and send to queue
        connect = AMQP()
        connect.initializequeue()
        connect.send_pika_json(sql, updatedata)

        ic(f"Successfully sent delete instruction to RabbitMQ queue")
        return True

    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return False


def insertLotInstructionRegister(
    ic,
    config,
    lot_no,
    process_name,
    instruction,
    payroll,
    process_code,
    flag,
    create_datetime,
):
    """
    Function to insert lot instruction register into the database via RabbitMQ.

    Args:
        ic: IceCream debug instance
        config: Configuration dictionary
        lot_no: Lot number (NOC0027)
        process_name: Process name (RTO0021)
        instruction: Instruction text (RTO0024)
        payroll: Employee payroll (CDC0145)
        process_code: Process code (NOC0008)
        flag: Status flag (CDC0068) - typically '1' for Active
        create_datetime: Creation datetime (HID1000) - format 'YYYY/MM/DD HH24:MI:SS'

    Returns:
        bool: True if successfully sent to queue, False otherwise
    """
    funcname = "insertLotInstructionRegister"

    try:
        # Get SQL from config
        sql = config.get("INSERT_LOT_INSTRUCTION_REGISTER")

        if not sql:
            error_msg = "INSERT_LOT_INSTRUCTION_REGISTER not found in config"
            ic(error_msg)
            error_log(ic, config, funcname, error_msg)
            return False

        # Prepare data as list of tuples (matching the bind variables :1 through :7)
        insertdata = [
            [
                lot_no,  # :1 - NOC0027
                process_name,  # :2 - RTO0021
                instruction,  # :3 - RTO0024
                payroll,  # :4 - CDC0145
                process_code,  # :5 - NOC0008
                flag,  # :6 - CDC0068
                create_datetime,  # :7 - HID1000
            ]
        ]

        ic(f"Sending to RabbitMQ - SQL: {sql}")
        ic(f"Data: {insertdata}")
        ic(
            f"Registering lot instruction - Lot: {lot_no}, Process: {process_name}, Code: {process_code}"
        )

        # Initialize AMQP connection and send to queue
        connect = AMQP()
        connect.initializequeue()
        connect.send_pika_json(sql, insertdata)

        ic(f"Successfully sent lot instruction register to RabbitMQ queue")
        return True

    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return False


async def getLotInstructionRegisters(ic, config, lot_no=None, process_name=None):
    """
    Function to get Lot Instruction Registers from the database.
    Fetches registers with flag = 1 (active registers)
    Optional filters: lot_no, process_name
    Returns lot number, process name, instruction, process code.
    """
    funcname = "getLotInstructionRegisters"
    result = None

    try:
        columns = "NOC0027, RTO0021, RTO0024, NOC0008"  # Lot No, Process Name, Instruction, Process Code
        table = "eprass.RTH0041"
        condition = {"CDC0068": "1"}  # Only get active registers (flag = 1)

        # Add optional filters
        if lot_no:
            condition["NOC0027"] = lot_no
        if process_name:
            condition["RTO0021"] = process_name

        result = await caller_func(
            ic=ic,
            config=config,
            table_name=table,
            columns=columns,
            condition=condition,
            mcp_server="eprass19c",
        )

        # Parse the result to extract registers
        if result and "data" in result:
            data = result["data"]
            if data.get("row_count", 0) > 0 and "rows" in data:
                rows = data["rows"]
                # Create list of dictionaries
                registers = []
                for row in rows:
                    if (
                        row[0] and row[1] and row[2]
                    ):  # Check if lot_no, process_name and instruction exist
                        registers.append(
                            {
                                "lot_no": row[0],
                                "process_name": row[1],
                                "instruction": row[2],
                                "process_code": row[3] if len(row) > 3 else None,
                            }
                        )
                return registers

        # Return empty list if not found
        return []

    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return []


def deleteLotInstructionRegister(
    ic, config, lot_no, process_name, instruction, modified_datetime
):
    """
    Function to 'delete' (flag as deleted) lot instruction register in the database via RabbitMQ.
    Actually performs an UPDATE to set CDC0068 = 2 (deleted flag)

    Args:
        ic: IceCream debug instance
        config: Configuration dictionary
        lot_no: Lot number (NOC0027) - used in WHERE clause
        process_name: Process name (RTO0021) - used in WHERE clause
        instruction: Instruction text (RTO0024) - used in WHERE clause
        modified_datetime: Modified datetime (HID0006) - format 'YYYY/MM/DD HH24:MI:SS'

    Returns:
        bool: True if successfully sent to queue, False otherwise
    """
    funcname = "deleteLotInstructionRegister"

    try:
        # Get SQL from config
        sql = config.get("DELETE_LOT_INSTRUCTION_REGISTER")

        if not sql:
            error_msg = "DELETE_LOT_INSTRUCTION_REGISTER not found in config"
            ic(error_msg)
            error_log(ic, config, funcname, error_msg)
            return False

        # Prepare data as list of tuples (matching the bind variables :1, :2, :3, :4, :5)
        updatedata = [
            [
                "2",  # :1 - CDC0068 (flag = 2 for deleted)
                modified_datetime,  # :2 - HID0006
                lot_no,  # :3 - NOC0027 (WHERE clause)
                process_name,  # :4 - RTO0021 (WHERE clause)
                instruction,  # :5 - RTO0024 (WHERE clause)
            ]
        ]

        ic(f"Sending to RabbitMQ - SQL: {sql}")
        ic(f"Data: {updatedata}")
        ic(
            f"Deleting lot instruction register - Lot: {lot_no}, Process: {process_name}, Instruction: {instruction}"
        )

        # Initialize AMQP connection and send to queue
        connect = AMQP()
        connect.initializequeue()
        connect.send_pika_json(sql, updatedata)

        ic(f"Successfully sent delete lot instruction register to RabbitMQ queue")
        return True

    except Exception as e:
        print(f"Error in {funcname}: {e}")
        ic(f"Error in {funcname}: {e}")
        error_log(ic, config, funcname, str(e))
        return False
