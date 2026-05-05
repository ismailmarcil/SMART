"""
app/performance.py — Suivi des performances et génération de logs.

Permet de mesurer le temps d'exécution de chaque étape du pipeline de reconnaissance
et de générer des rapports structurés (terminal + JSON).
"""

import time
import json
import uuid
from datetime import datetime
from pathlib import Path
from contextlib import contextmanager
from typing import Optional, Dict, List, Any


class PerformanceTracker:
    """
    Tracker centralisé pour mesurer les performances de chaque étape du pipeline.
    
    Utilisation:
    ```python
    tracker = PerformanceTracker(gps_enabled=True, db_size=1500)
    
    with tracker.step("embedding"):
        # code à mesurer
        pass
    
    with tracker.step("retrieval"):
        # code à mesurer
        pass
    
    logs = tracker.finalize()  # affiche + sauvegarde JSON
    ```
    """
    
    def __init__(self, gps_enabled: bool = True, db_size: int = 0, request_id: Optional[str] = None):
        """
        Initialise le tracker.
        
        Args:
            gps_enabled: si le filtrage GPS est activé
            db_size: nombre de documents dans la base ChromaDB
            request_id: identifiant unique de la requête (généré si non fourni)
        """
        self.request_id = request_id or str(uuid.uuid4())[:8]
        self.gps_enabled = gps_enabled
        self.db_size = db_size
        self.start_time = time.time()
        self.steps: List[Dict[str, Any]] = []
        self._current_step = None
        self._logs_dir = Path(__file__).resolve().parent.parent / "logs"
        self._logs_dir.mkdir(exist_ok=True)
    
    @contextmanager
    def step(self, step_name: str):
        """
        Context manager pour mesurer une étape.
        
        Args:
            step_name: nom descriptif de l'étape
            
        Utilisation:
            with tracker.step("embedding"):
                # code
        """
        step_data = {
            "name": step_name,
            "start_time": time.time(),
            "start_timestamp": datetime.now().isoformat(),
            "duration_ms": 0,
        }
        
        try:
            yield
        finally:
            step_data["duration_ms"] = (time.time() - step_data["start_time"]) * 1000
            self.steps.append(step_data)
    
    def finalize(self) -> Dict[str, Any]:
        """
        Finalise le tracking, affiche dans le terminal et sauvegarde le JSON.
        
        Retourne:
            Dictionnaire contenant les logs structurés
        """
        total_duration = (time.time() - self.start_time) * 1000
        
        logs = {
            "request_id": self.request_id,
            "timestamp": datetime.now().isoformat(),
            "gps_enabled": self.gps_enabled,
            "db_size": self.db_size,
            "steps": self.steps,
            "total_duration_ms": total_duration,
        }
        
        # Affichage dans le terminal
        self._print_report(logs)
        
        # Sauvegarde JSON
        self._save_json(logs)
        
        return logs
    
    def _print_report(self, logs: Dict[str, Any]) -> None:
        """Affiche un rapport formaté dans le terminal."""
        print("\n" + "=" * 70)
        print(f"🎬 REQUEST {logs['request_id']} — Rapport de Performance")
        print("=" * 70)
        
        # Afficher chaque étape
        for step in logs["steps"]:
            duration = step["duration_ms"]
            name = step["name"]
            
            # Coloration basée sur la durée (simple heuristique)
            if duration < 50:
                marker = "⚡"
            elif duration < 200:
                marker = "✓"
            else:
                marker = "⚠"
            
            print(f"  {marker} {name:<25} : {duration:>7.1f}ms")
        
        print("-" * 70)
        
        # Résumé
        gps_status = "ON (avec filtre)" if logs["gps_enabled"] else "OFF (sans filtre)"
        db_info = f"DB: {logs['db_size']} docs" if logs["db_size"] > 0 else "DB: ??"
        
        print(f"  📊 TOTAL: {logs['total_duration_ms']:.1f}ms | {db_info} | GPS: {gps_status}")
        print("=" * 70)
        print(f"📁 Logs saved: {self._get_log_filename()}")
        print()
    
    def _save_json(self, logs: Dict[str, Any]) -> None:
        """Sauvegarde les logs en JSON."""
        filename = self._get_log_filename()
        filepath = self._logs_dir / filename
        
        with open(filepath, "w") as f:
            json.dump(logs, f, indent=2, ensure_ascii=False)
    
    def _get_log_filename(self) -> str:
        """Génère le nom du fichier de log."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"request_{self.request_id}_{timestamp}.json"
