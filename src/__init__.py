from chimerax.core.toolshed import BundleAPI


class FreeMaskAPI(BundleAPI):
    api_version = 1

    @staticmethod
    def start_tool(session, bi, ti):
        from .tool import FreeMask
        from chimerax.core.tools import get_singleton
        return get_singleton(session, FreeMask, ti.name, create=True, display=True)


bundle_api = FreeMaskAPI()
