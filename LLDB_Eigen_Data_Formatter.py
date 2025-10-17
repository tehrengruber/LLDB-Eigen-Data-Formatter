import lldb
import os

def __lldb_init_module (debugger, dict):
    debugger.HandleCommand("type summary add -x \"Eigen::Matrix\" -F LLDB_Eigen_Data_Formatter.format_matrix")
    debugger.HandleCommand("type summary add -x \"Eigen::Array\" -F LLDB_Eigen_Data_Formatter.format_matrix")
    debugger.HandleCommand("type summary add -x \"Eigen::SparseMatrix\" -F LLDB_Eigen_Data_Formatter.format_matrix")

    # Add commands to control sparse matrix format
    debugger.HandleCommand("command script add -f LLDB_Eigen_Data_Formatter.eigen_sparse_coordinate eigen_sparse_coordinate")
    debugger.HandleCommand("command script add -f LLDB_Eigen_Data_Formatter.eigen_sparse_dense eigen_sparse_dense")

# Define a context manager to suppress stdout and stderr.
#  see http://stackoverflow.com/questions/11130156/suppress-stdout-stderr-print-from-python-functions
class suppress_stdout_stderr(object):
    def __init__(self):
        # Open a pair of null files
        self.null_fds =  [os.open(os.devnull,os.O_RDWR) for x in range(2)]
        # Save the actual stdout (1) and stderr (2) file descriptors.
        self.save_fds = (os.dup(1), os.dup(2))

    def __enter__(self):
        # Assign the null pointers to stdout and stderr.
        os.dup2(self.null_fds[0],1)
        os.dup2(self.null_fds[1],2)

    def __exit__(self, *_):
        # Re-assign the real stdout/stderr back to (1) and (2)
        os.dup2(self.save_fds[0],1)
        os.dup2(self.save_fds[1],2)
        # Close the null files
        os.close(self.null_fds[0])
        os.close(self.null_fds[1])

def evaluate_expression(valobj, expr):
    return valobj.GetProcess().GetSelectedThread().GetSelectedFrame().EvaluateExpression(expr)


def _row_element(valobj, row, rows, cols):
    for i in range(row, rows*cols, rows):
        yield valobj.GetChildAtIndex(i, lldb.eNoDynamicValues, True).GetValue()


def print_raw_matrix(valobj, rows, cols):
    if rows*cols > 100:
      return "[matrix too large]"
    output = ""
    # print matrix dimensions
    output += "rows: " + str(rows) + ", cols: " + str(cols) + "\n["

    # determine padding
    padding = 1
    for i in range(0, rows*cols):
        padding = max(padding, len(str(valobj.GetChildAtIndex(i, lldb.eNoDynamicValues, True).GetValue())))

    # print values
    for j in range(0, rows):
        if j!=0:
            output += " "

        output += "".join(val.rjust(padding+1, ' ') for val in _row_element(valobj, j, rows, cols)) + ";\n"
        
    return output + " ]\n"

def fixed_sized_matrix_to_string(valobj):
    data = valobj.GetValueForExpressionPath(".m_storage.m_data.array")
    num_data_elements = data.GetNumChildren()

    # return usual summary if storage can not be accessed
    if not data.IsValid():
        return valobj.GetSummary()

    # determine expression path of the current valobj
    stream = lldb.SBStream()
    valobj.GetExpressionPath(stream)
    valobj_expression_path = stream.GetData()

    # determine rows and cols
    rows = cols = 0
    with suppress_stdout_stderr():
        # todo: check result is valid
        rows = evaluate_expression(valobj, valobj_expression_path+".rows()").GetValueAsSigned()
        cols = evaluate_expression(valobj, valobj_expression_path+".cols()").GetValueAsSigned()
        #rows = lldb.frame.EvaluateExpression(valobj_expression_path+".rows()").GetValueAsSigned()
        #cols = lldb.frame.EvaluateExpression(valobj_expression_path+".cols()").GetValueAsSigned()

    #print(valobj.CreateValueFromExpression("bla", valobj_expression_path+".rows()"))

    # check that the data layout fits a regular dense matrix
    if rows*cols != num_data_elements:
      print("error: eigen data formatter: could not infer data layout. printing raw data instead")
      cols = 1
      rows = num_data_elements
    
    return print_raw_matrix(data, rows, cols)

def dynamically_sized_matrix_to_string(valobj):
    data = valobj.GetValueForExpressionPath(".m_storage.m_data")
    num_data_elements = data.GetNumChildren()

    # return usual summary if storage can not be accessed
    if not data.IsValid():
        return valobj.GetSummary()

    # determine expression path of the current valobj
    stream = lldb.SBStream()
    valobj.GetExpressionPath(stream)
    valobj_expression_path = stream.GetData()

    # determine rows and cols
    rows = cols = 0
    with suppress_stdout_stderr():
        # todo: check result is valid
        rows = evaluate_expression(valobj, valobj_expression_path+".rows()").GetValueAsSigned()
        cols = evaluate_expression(valobj, valobj_expression_path+".cols()").GetValueAsSigned()

    # try to access last value (if this throws an exception the matrix is probably not declared yet)
    memory_accessable = True
    try:
        valobj.GetChildAtIndex(rows*cols, lldb.eNoDynamicValues, True).GetValue()
    except:
        memory_accessable = False

    if not memory_accessable:
        return "[uninitialized]"

    return print_raw_matrix(data, rows, cols)

def print_sparse_matrix_coordinate_format(valobj, rows, cols, nnz):
    if nnz > 100:
        return f"[sparse matrix too large: {nnz} non-zeros]"

    output = f"rows: {rows}, cols: {cols}, nnz: {nnz}\n"

    # determine expression path of the current valobj
    stream = lldb.SBStream()
    valobj.GetExpressionPath(stream)
    valobj_expression_path = stream.GetData()

    # Access sparse matrix data through Eigen's compressed storage
    try:
        with suppress_stdout_stderr():
            # Get the outer index array (column pointers for compressed column storage)
            outer_indexs_expr = f"({valobj_expression_path}).outerIndexPtr()"
            inner_indexs_expr = f"({valobj_expression_path}).innerIndexPtr()"
            values_expr = f"({valobj_expression_path}).valuePtr()"

            # For coordinate format, iterate through non-zero elements
            output += "["
            for k in range(nnz):
                # Get value
                value_expr = f"({values_expr})[{k}]"
                value = evaluate_expression(valobj, value_expr).GetValue()

                # Get inner index (row for column-major storage)
                inner_idx_expr = f"({inner_indexs_expr})[{k}]"
                inner_idx = evaluate_expression(valobj, inner_idx_expr).GetValueAsSigned()

                # Find outer index (column) by searching outer index array
                outer_idx = 0
                for j in range(cols):
                    outer_start_expr = f"({outer_indexs_expr})[{j}]"
                    outer_end_expr = f"({outer_indexs_expr})[{j+1}]"
                    outer_start = evaluate_expression(valobj, outer_start_expr).GetValueAsSigned()
                    outer_end = evaluate_expression(valobj, outer_end_expr).GetValueAsSigned()
                    if outer_start <= k < outer_end:
                        outer_idx = j
                        break

                if k > 0:
                    output += ", "
                output += f"({inner_idx}, {outer_idx}): {value}"

            output += "]\n"

    except Exception as e:
        return f"[error reading sparse matrix data: {str(e)}]"

    return output

def print_sparse_matrix_dense_format(valobj, rows, cols, nnz):
    if rows * cols > 100:
        return f"[sparse matrix too large for dense format: {rows}x{cols}]"

    output = f"rows: {rows}, cols: {cols}, nnz: {nnz}\n["

    # determine expression path of the current valobj
    stream = lldb.SBStream()
    valobj.GetExpressionPath(stream)
    valobj_expression_path = stream.GetData()

    try:
        with suppress_stdout_stderr():
            # Create a dense representation
            dense_matrix = {}

            # Access sparse matrix data
            outer_indexs_expr = f"({valobj_expression_path}).outerIndexPtr()"
            inner_indexs_expr = f"({valobj_expression_path}).innerIndexPtr()"
            values_expr = f"({valobj_expression_path}).valuePtr()"

            # Fill dense matrix representation
            for k in range(nnz):
                # Get value
                value_expr = f"({values_expr})[{k}]"
                value = evaluate_expression(valobj, value_expr).GetValue()

                # Get inner index (row for column-major storage)
                inner_idx_expr = f"({inner_indexs_expr})[{k}]"
                inner_idx = evaluate_expression(valobj, inner_idx_expr).GetValueAsSigned()

                # Find outer index (column)
                outer_idx = 0
                for j in range(cols):
                    outer_start_expr = f"({outer_indexs_expr})[{j}]"
                    outer_end_expr = f"({outer_indexs_expr})[{j+1}]"
                    outer_start = evaluate_expression(valobj, outer_start_expr).GetValueAsSigned()
                    outer_end = evaluate_expression(valobj, outer_end_expr).GetValueAsSigned()
                    if outer_start <= k < outer_end:
                        outer_idx = j
                        break

                dense_matrix[(inner_idx, outer_idx)] = value

            # determine padding
            padding = 1
            for (r, c), val in dense_matrix.items():
                padding = max(padding, len(str(val)))
            padding = max(padding, len("0"))

            # Print dense format
            for i in range(rows):
                if i != 0:
                    output += " "
                for j in range(cols):
                    val = dense_matrix.get((i, j), "0")
                    output += str(val).rjust(padding + 1, ' ')
                output += ";\n"

    except Exception as e:
        return f"[error reading sparse matrix data: {str(e)}]"

    return output + " ]\n"

def sparse_matrix_to_string(valobj, format_type="coordinate"):
    # determine expression path of the current valobj
    stream = lldb.SBStream()
    valobj.GetExpressionPath(stream)
    valobj_expression_path = stream.GetData()

    # determine rows, cols, and non-zeros
    rows = cols = nnz = 0
    with suppress_stdout_stderr():
        try:
            rows = evaluate_expression(valobj, valobj_expression_path+".rows()").GetValueAsSigned()
            cols = evaluate_expression(valobj, valobj_expression_path+".cols()").GetValueAsSigned()
            nnz = evaluate_expression(valobj, valobj_expression_path+".nonZeros()").GetValueAsSigned()
        except:
            return "[error reading sparse matrix dimensions]"

    if format_type == "coordinate":
        return print_sparse_matrix_coordinate_format(valobj, rows, cols, nnz)
    else:
        return print_sparse_matrix_dense_format(valobj, rows, cols, nnz)

def eigen_sparse_coordinate(debugger, command, result, internal_dict):
    """Switch sparse matrix display to coordinate format: (row, col): value"""
    os.environ['EIGEN_SPARSE_FORMAT'] = 'coordinate'
    result.AppendMessage("Eigen sparse matrices will now display in coordinate format: (row, col): value")

def eigen_sparse_dense(debugger, command, result, internal_dict):
    """Switch sparse matrix display to dense format"""
    os.environ['EIGEN_SPARSE_FORMAT'] = 'dense'
    result.AppendMessage("Eigen sparse matrices will now display in dense format")

def format_matrix(valobj,internal_dict):
    # Check if it's a sparse matrix
    type_name = valobj.GetType().GetName()
    if "SparseMatrix" in type_name:
        # You can control format through environment variable or debugger settings
        # For now, default to coordinate format
        format_type = os.environ.get('EIGEN_SPARSE_FORMAT', 'coordinate')
        return sparse_matrix_to_string(valobj, format_type)

    # determine type for dense matrices
    if valobj.GetValueForExpressionPath(".m_storage.m_data.array").IsValid():
        return fixed_sized_matrix_to_string(valobj)
    elif valobj.GetValueForExpressionPath(".m_storage.m_data").GetType().IsPointerType():
        return dynamically_sized_matrix_to_string(valobj)
    else:
        return valobj.GetSummary()
