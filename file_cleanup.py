#!/usr/bin/env python3
"""
Automatic File Cleanup System
Limpia archivos temporales y antiguos automáticamente

Uso: python file_cleanup.py
"""

import os
import time
from pathlib import Path
from dataclasses import dataclass
from typing import List, Set
from abc import ABC, abstractmethod


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

@dataclass
class CleanupConfig:
    """Configuración del sistema de limpieza"""
    directories: List[str] = None
    file_extensions: Set[str] = None
    days_old: int = 7
    dry_run: bool = False  # Cambiar a True para simular sin borrar
    
    def __post_init__(self):
        if self.directories is None:
            self.directories = ['./temp', './logs', './cache', './__pycache__']
        if self.file_extensions is None:
            self.file_extensions = {'.tmp', '.log', '.cache', '.pyc', '.pyo'}


# ============================================================================
# DOMAIN MODELS - Principios SOLID
# ============================================================================

@dataclass
class FileInfo:
    """Value Object - Información de archivo"""
    path: Path
    size: int
    modified_time: float
    extension: str
    
    def age_in_days(self) -> float:
        """Calcula la edad del archivo en días"""
        return (time.time() - self.modified_time) / (24 * 3600)
    
    def size_mb(self) -> float:
        """Retorna el tamaño en MB"""
        return self.size / (1024 * 1024)


class CleanupStrategy(ABC):
    """Interface Segregation - Estrategia de limpieza"""
    
    @abstractmethod
    def should_delete(self, file_info: FileInfo) -> bool:
        """Determina si un archivo debe ser eliminado"""
        pass


class AgeBasedStrategy(CleanupStrategy):
    """Estrategia basada en edad del archivo"""
    
    def __init__(self, days_threshold: int):
        self.days_threshold = days_threshold
    
    def should_delete(self, file_info: FileInfo) -> bool:
        return file_info.age_in_days() > self.days_threshold


class ExtensionBasedStrategy(CleanupStrategy):
    """Estrategia basada en extensión de archivo"""
    
    def __init__(self, extensions: Set[str]):
        self.extensions = extensions
    
    def should_delete(self, file_info: FileInfo) -> bool:
        return file_info.extension in self.extensions


class CompositeStrategy(CleanupStrategy):
    """Open/Closed Principle - Composición de estrategias"""
    
    def __init__(self, strategies: List[CleanupStrategy]):
        self.strategies = strategies
    
    def should_delete(self, file_info: FileInfo) -> bool:
        return all(strategy.should_delete(file_info) for strategy in self.strategies)


# ============================================================================
# SERVICES - Single Responsibility
# ============================================================================

class FileScanner:
    """Responsable de escanear archivos"""
    
    def scan_directory(self, directory: str) -> List[FileInfo]:
        """Escanea un directorio recursivamente"""
        files = []
        dir_path = Path(directory)
        
        if not dir_path.exists():
            return files
        
        for item in dir_path.rglob('*'):
            if item.is_file():
                try:
                    stat = item.stat()
                    files.append(FileInfo(
                        path=item,
                        size=stat.st_size,
                        modified_time=stat.st_mtime,
                        extension=item.suffix
                    ))
                except (PermissionError, OSError):
                    continue
        
        return files


class FileDeleter:
    """Responsable de eliminar archivos"""
    
    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
    
    def delete(self, file_info: FileInfo) -> bool:
        """Elimina un archivo"""
        try:
            if self.dry_run:
                print(f"  [DRY RUN] Borraría: {file_info.path}")
                return True
            else:
                file_info.path.unlink()
                return True
        except (PermissionError, OSError) as e:
            print(f"  ❌ Error borrando {file_info.path}: {e}")
            return False


class Logger:
    """Responsable del logging"""
    
    @staticmethod
    def info(message: str):
        print(f"ℹ️  {message}")
    
    @staticmethod
    def success(message: str):
        print(f"✅ {message}")
    
    @staticmethod
    def warning(message: str):
        print(f"⚠️  {message}")
    
    @staticmethod
    def error(message: str):
        print(f"❌ {message}")


class StatisticsCollector:
    """Colecta estadísticas de limpieza"""
    
    def __init__(self):
        self.scanned = 0
        self.deleted = 0
        self.freed_bytes = 0
    
    def record_scan(self):
        self.scanned += 1
    
    def record_deletion(self, file_size: int):
        self.deleted += 1
        self.freed_bytes += file_size
    
    def get_freed_mb(self) -> float:
        return self.freed_bytes / (1024 * 1024)
    
    def print_summary(self):
        print('\n' + '=' * 60)
        print('📊 RESUMEN DE LIMPIEZA')
        print('=' * 60)
        print(f"Archivos escaneados: {self.scanned}")
        print(f"Archivos eliminados: {self.deleted}")
        print(f"Espacio liberado: {self.get_freed_mb():.2f} MB")
        print('=' * 60)


# ============================================================================
# ORCHESTRATOR - Dependency Inversion
# ============================================================================

class CleanupOrchestrator:
    """Orquesta el proceso completo de limpieza"""
    
    def __init__(
        self,
        config: CleanupConfig,
        scanner: FileScanner,
        deleter: FileDeleter,
        strategy: CleanupStrategy,
        logger: Logger,
        stats: StatisticsCollector
    ):
        self.config = config
        self.scanner = scanner
        self.deleter = deleter
        self.strategy = strategy
        self.logger = logger
        self.stats = stats
    
    def run(self):
        """Ejecuta el proceso de limpieza"""
        self.logger.info("🧹 Iniciando limpieza de archivos...\n")
        
        for directory in self.config.directories:
            self._clean_directory(directory)
        
        self.stats.print_summary()
    
    def _clean_directory(self, directory: str):
        """Limpia un directorio específico"""
        dir_path = Path(directory)
        
        if not dir_path.exists():
            self.logger.warning(f"Directorio no existe: {directory}")
            return
        
        self.logger.info(f"📁 Escaneando: {directory}")
        
        files = self.scanner.scan_directory(directory)
        
        for file_info in files:
            self.stats.record_scan()
            
            if self.strategy.should_delete(file_info):
                if self.deleter.delete(file_info):
                    self.stats.record_deletion(file_info.size)
                    self.logger.success(f"Eliminado: {file_info.path}")


# ============================================================================
# FACTORY - Creación de objetos
# ============================================================================

class CleanupFactory:
    """Factory para crear el sistema de limpieza"""
    
    @staticmethod
    def create(config: CleanupConfig) -> CleanupOrchestrator:
        """Crea una instancia configurada del orquestador"""
        
        # Crear estrategias
        age_strategy = AgeBasedStrategy(config.days_old)
        ext_strategy = ExtensionBasedStrategy(config.file_extensions)
        composite_strategy = CompositeStrategy([age_strategy, ext_strategy])
        
        # Crear servicios
        scanner = FileScanner()
        deleter = FileDeleter(dry_run=config.dry_run)
        logger = Logger()
        stats = StatisticsCollector()
        
        # Crear orquestador
        return CleanupOrchestrator(
            config=config,
            scanner=scanner,
            deleter=deleter,
            strategy=composite_strategy,
            logger=logger,
            stats=stats
        )


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Función principal"""
    
    # Configuración
    config = CleanupConfig(
        directories=['./temp', './logs', './cache', './__pycache__'],
        file_extensions={'.tmp', '.log', '.cache', '.pyc', '.pyo'},
        days_old=7,
        dry_run=False  # Cambiar a True para probar sin borrar
    )
    
    # Crear y ejecutar
    orchestrator = CleanupFactory.create(config)
    orchestrator.run()


if __name__ == '__main__':
    main() 