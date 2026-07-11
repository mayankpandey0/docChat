import os
import shutil
import tempfile
import logging
from pathlib import Path
from typing import List, Optional
import git

logger = logging.getLogger(__name__)

class GitRepoLoader:
    """
    Clones a GitHub repo (shallow clone) and walks the file tree.
    """

    def __init__(self, repo_url: str, tmp_dir: Optional[str] = None):
        self.repo_url = repo_url.strip()
        # Use a cross-platform temp directory if not specified
        if tmp_dir:
            self.base_tmp_dir = Path(tmp_dir)
        else:
            self.base_tmp_dir = Path(tempfile.gettempdir()) / "docchat"
        
        self.base_tmp_dir.mkdir(parents=True, exist_ok=True)
        self.clone_path: Optional[Path] = None

    def clone(self) -> Path:
        """
        Performs a shallow clone (depth=1) of the repository.
        Returns the Path to the cloned repository.
        """
        # Create a unique sub-directory inside the temp directory for this repository clone
        # This prevents collisions between concurrent runs or different repos
        repo_name = self.repo_url.split("/")[-1].replace(".git", "")
        self.clone_path = Path(tempfile.mkdtemp(dir=str(self.base_tmp_dir), prefix=f"{repo_name}_"))
        
        logger.info(f"Cloning {self.repo_url} into {self.clone_path}...")
        try:
            git.Repo.clone_from(
                self.repo_url,
                str(self.clone_path),
                depth=1,
                multi_options=["--single-branch"]
            )
            logger.info("Clone completed successfully.")
            return self.clone_path
        except Exception as e:
            logger.error(f"Failed to clone repository {self.repo_url}: {e}")
            self.cleanup()
            raise RuntimeError(f"Failed to clone repository: {e}") from e

    def get_files(self) -> List[Path]:
        """
        Returns a list of all files found in the cloned repository directory.
        Checks that clone has been executed first.
        Filtering will be performed by the RepoGuard.
        """
        if not self.clone_path or not self.clone_path.exists():
            raise ValueError("Repository has not been cloned yet. Call clone() first.")

        all_files = []
        for root, dirs, files in os.walk(self.clone_path):
            # Modify dirs in-place to avoid traversing hidden folders like .git
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            
            for file in files:
                file_path = Path(root) / file
                all_files.append(file_path)

        return all_files

    def cleanup(self) -> None:
        """
        Removes the cloned repository directory to free disk space.
        """
        if self.clone_path and self.clone_path.exists():
            logger.info(f"Cleaning up temporary directory: {self.clone_path}")
            try:
                # git repositories can have read-only files on Windows, which standard rmtree might fail on.
                # We can handle this with an error handler.
                def onerror(func, path, exc_info):
                    import stat
                    if not os.access(path, os.W_OK):
                        os.chmod(path, stat.S_IWRITE)
                        func(path)
                
                shutil.rmtree(self.clone_path, onerror=onerror)
            except Exception as e:
                logger.warning(f"Error while cleaning up clone path {self.clone_path}: {e}")
            finally:
                self.clone_path = None
