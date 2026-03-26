import uuid
from typing import List
from src.agent.models import SoftwareArtifact, ServiceArtifact, PersistenceArtifact, ArtifactRelationship # type: ignore

class RelationshipMapper:
    """Interlinks disparate system artifacts (like services and crons) to their parent SoftwarePackages."""
    
    def map_relationships(self, software: List[SoftwareArtifact], services: List[ServiceArtifact], persistences: List[PersistenceArtifact]) -> List[ArtifactRelationship]:
        relationships = []
        
        # Simple heuristic mapper for the MVP
        for svc in services:
            owner = self._find_owner(svc.service_name, svc.binary_path, software)
            if owner:
                svc.owner_artifact_id = owner.artifact_id
                rel = ArtifactRelationship(
                    relationship_id=str(uuid.uuid4()),
                    source_artifact_id=owner.artifact_id,
                    target_artifact_id=owner.artifact_id, 
                    relationship_type="owns_service"
                )
                relationships.append(rel)
        
        for p in persistences:
            owner = self._find_owner("cron", p.target_path, software)
            if owner:
                p.owner_artifact_id = owner.artifact_id
                rel = ArtifactRelationship(
                    relationship_id=str(uuid.uuid4()),
                    source_artifact_id=owner.artifact_id,
                    target_artifact_id=owner.artifact_id,
                    relationship_type="owns_persistence"
                )
                relationships.append(rel)
                
        return relationships

    def _find_owner(self, name_hint: str, path_hint: str, software: List[SoftwareArtifact]) -> SoftwareArtifact:
        """Attempt to guess which logical application owns a particular service or cron file."""
        if not software:
            return None
            
        name_hint = name_hint.lower() if name_hint else ""
        path_hint = path_hint.lower() if path_hint else ""
        
        for sw in software:
            if sw.normalized_name and sw.normalized_name in name_hint:
                return sw
            if path_hint and sw.normalized_name and sw.normalized_name in path_hint:
                return sw
                
        return None
