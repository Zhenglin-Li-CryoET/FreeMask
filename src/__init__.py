from chimerax.core.toolshed import BundleAPI


class FreeMaskAPI(BundleAPI):
    api_version = 1

    @staticmethod
    def start_tool(session, bi, ti):
        return FreeMaskAPI.panel(session)

    @staticmethod
    def run_provider(session, name, mgr, **kw):
        FreeMaskAPI.panel(session).toolbar_action(name)

    @staticmethod
    def panel(session):
        from .tool import FreeMask
        from chimerax.core.tools import get_singleton
        return get_singleton(session, FreeMask, "FreeMask", create=True, display=True)


bundle_api = FreeMaskAPI()
