import deepgram
import pkgutil
import inspect

def find_class(module, class_name):
    if hasattr(module, class_name):
        print(f"Found {class_name} in {module.__name__}")
        return True
    
    if hasattr(module, "__path__"):
        for converter, name, ispkg in pkgutil.iter_modules(module.__path__):
            try:
                submodule_name = f"{module.__name__}.{name}"
                submodule = __import__(submodule_name, fromlist=[""])
                if find_class(submodule, class_name):
                    return True
            except Exception:
                pass
    return False

print("Searching for LiveTranscriptionEvents...")
find_class(deepgram, "LiveTranscriptionEvents")
print("Searching for LiveOptions...")
find_class(deepgram, "LiveOptions")
