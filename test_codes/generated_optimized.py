from numba import njit
import numpy as np

@njit(parallel=True)
def sum_two_numbers_optimized(a_np_arr, b_np_arr):
    return a_np_arr + b_np_arr

if __name__ == "__main__":
    a_val = 2
    b_val = 3

    a_array = np.array([a_val], dtype=np.int64)
    b_array = np.array([b_val], dtype=np.int64)

    result_array = sum_two_numbers_optimized(a_array, b_array)

    final_sum = result_array[0]

    print(final_sum)