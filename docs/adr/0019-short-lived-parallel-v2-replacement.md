# Short-Lived Parallel V2 Replacement

The existing MVP remains runnable only as a comparison and migration-validation path while the v2 operational intelligence loop is built through independent FastAPI, React, worker, scheduler, and v2 schema entry points. After the first vertical slice passes acceptance, v2 becomes the default, no new features are added to the legacy WSGI application, and the legacy path is removed after migration validation rather than maintained through long-term dual writes.
