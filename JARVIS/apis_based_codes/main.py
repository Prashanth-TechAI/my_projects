import time
import sys
import signal
import multiprocessing as mp


def run_jarvis():
    # Import inside the child to avoid side effects on the parent.
    import jarvis_v2v
    jarvis_v2v.main()


def run_ui():
    import ui
    ui.main()


def terminate_process(p: mp.Process, name: str):
    if p.is_alive():
        try:
            # Try a gentler stop first (SIGTERM on POSIX)
            if hasattr(p, "terminate"):
                p.terminate()
        except Exception:
            pass

        # Give it a moment to exit cleanly
        p.join(timeout=3)

    if p.is_alive():
        try:
            # Hard kill as last resort (Python 3.8+)
            if hasattr(p, "kill"):
                p.kill()
        except Exception:
            pass


def main():
    # Use spawn for cross-platform safety (Windows/macOS-friendly)
    try:
        mp.set_start_method("spawn")
    except RuntimeError:
        # Already set by another library — that's fine.
        pass

    ui_proc = mp.Process(target=run_ui, name="UI")
    jarvis_proc = mp.Process(target=run_jarvis, name="JARVIS")

    ui_proc.start()
    jarvis_proc.start()

    print("✅ Launched UI and JARVIS.")
    print("🔧 Close the UI window or press Ctrl+C to quit both.")

    try:
        # Keep the parent alive while both children are running.
        while True:
            if not ui_proc.is_alive():
                print("ℹ️ UI exited — shutting down JARVIS.")
                break
            if not jarvis_proc.is_alive():
                print("ℹ️ JARVIS exited — shutting down UI.")
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n🛑 Ctrl+C received — stopping...")
    finally:
        terminate_process(ui_proc, "UI")
        terminate_process(jarvis_proc, "JARVIS")

        # Ensure both are cleaned up
        ui_proc.join(timeout=2)
        jarvis_proc.join(timeout=2)

        print("👋 Goodbye!")


if __name__ == "__main__":
    main()
