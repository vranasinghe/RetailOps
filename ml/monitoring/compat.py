"""Import bridge for Evidently 0.7.23 on pandas 3.1.

pandas 3.1 removed ``infer_dtype_from_object``. Evidently still imports it while
loading, and no 0.7 release has shipped the fix. The replacement is the public
``pandas.api.types.pandas_dtype(value).type``.
"""

from __future__ import annotations


def install_evidently_pandas_shim() -> None:
    """Register the missing pandas helper before Evidently is imported."""
    import pandas as pd
    import pandas.core.dtypes.common as common

    if hasattr(common, "infer_dtype_from_object"):
        return

    def infer_dtype_from_object(value: object) -> type:
        resolved = pd.api.types.pandas_dtype(value).type
        if not isinstance(resolved, type):
            raise TypeError("pandas dtype did not resolve to a type")
        return resolved

    common.infer_dtype_from_object = infer_dtype_from_object
