import os
# Python's secure DLL search path includes the installed UCRT64 runtime.
if os.name == "nt":
    ucrt_runtime = os.add_dll_directory(r"C:\msys64\ucrt64\bin")
