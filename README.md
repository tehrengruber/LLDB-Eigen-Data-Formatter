# LLDB Eigen Data Formatter

LLDB Data Formatter for dense matrices, vectors, and sparse matrices of the [Eigen](http://eigen.tuxfamily.org) library.

## Example

```cpp
Eigen::Matrix<double, 3, 4> A;
A << 1, 2, 3, 4,
    5, 6, 7, 8,
    9, 10, 11, 12;
```

Corresponding output in LLDB

```
(lldb) print A
(Eigen::Matrix<double, 3, 4, 0, 3, 4>) $2 = rows: 3, cols: 4
[ 1   2   3   4;
  5   6   7   8;
  9  10  11  12;
]
```

## Sparse Matrix Support

The formatter also supports Eigen sparse matrices with two display formats:

### Coordinate Format (default)
```cpp
Eigen::SparseMatrix<double> sparse(4, 4);
sparse.insert(0, 0) = 1.0;
sparse.insert(1, 1) = 2.0;
sparse.insert(0, 3) = 5.0;
sparse.makeCompressed();
```

Output in LLDB:
```
(lldb) print sparse
(Eigen::SparseMatrix<double, 0, int>) $1 = rows: 4, cols: 4, nnz: 3
[(0, 0): 1, (1, 1): 2, (0, 3): 5]
```

### Dense Format
```
(lldb) eigen_sparse_dense
Eigen sparse matrices will now display in dense format
(lldb) print sparse
(Eigen::SparseMatrix<double, 0, int>) $2 = rows: 4, cols: 4, nnz: 3
[ 1   0   0   5;
  0   2   0   0;
  0   0   0   0;
  0   0   0   0;
]
```

### Format Control Commands
- `eigen_sparse_coordinate` - Switch to coordinate format: (row, col): value
- `eigen_sparse_dense` - Switch to dense format display

## Installation

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/tehrengruber/LLDB-Eigen-Data-Formatter/master/tools/install.sh)"
```

__Manual Installation__

```bash
INSTALL_PATH=~/.lldb-eigen-data-formatter
git clone https://github.com/tehrengruber/LLDB-Eigen-Data-Formatter.git $INSTALL_PATH
echo 'command script import "'$INSTALL_PATH'/LLDB_Eigen_Data_Formatter.py"' >> ~/.lldbinit
```

__Uninstallation__

```bash
rm -fr ~/.lldb-eigen-data-formatter
```

Afterwards remove the `command script import` command in `~/.lldbinit`.

## License

Copyright © 2016 Till Ehrengruber

Distributed under the GNU GENERAL PUBLIC LICENSE.
