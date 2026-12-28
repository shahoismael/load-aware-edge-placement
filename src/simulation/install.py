"""Copy the simulator classes of this repository into an EISim source tree.

  git clone https://github.com/hennas/EISim
  python src/simulation/install.py EISim

EISim's Main.java is replaced (a copy is kept as Main.java.orig) and five classes are
added. No other EISim file is changed. The project is then compiled with Maven.
"""
import glob
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    project = os.path.join(os.path.abspath(sys.argv[1]), "EISim")
    base = os.path.join(project, "src", "main", "java", "com", "github", "hennas", "eisim")
    if not os.path.isfile(os.path.join(project, "pom.xml")):
        raise SystemExit("no EISim/pom.xml under " + sys.argv[1])
    main_java = os.path.join(base, "Main.java")
    if not os.path.exists(main_java + ".orig"):
        shutil.copy(main_java, main_java + ".orig")
    shutil.copy(os.path.join(ROOT, "simulator", "Main.java"), main_java)
    for f in glob.glob(os.path.join(ROOT, "simulator", "defaultclasses", "*.java")):
        shutil.copy(f, os.path.join(base, "defaultclasses"))
    mvn = shutil.which("mvn")
    if not mvn:
        raise SystemExit("Maven (mvn) was not found on the path")
    subprocess.run([mvn, "-q", "-DskipTests", "compile", "dependency:build-classpath",
                    "-Dmdep.outputFile=" + os.path.join(project, "target", "classpath.txt")],
                   cwd=project, check=True)
    print("installed and compiled:", project)


if __name__ == "__main__":
    main()
