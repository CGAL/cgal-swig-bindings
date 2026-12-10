import json
import sys
import os
import subprocess
from skbuild_conan import setup

# Define CGAL modules
CGAL_MODULES = [
    'AABB_tree', 'Advancing_front_surface_reconstruction', 'Alpha_shape_2',
    'Alpha_wrap_3', 'Box_intersection_d', 'Classification', 'Convex_hull_2',
    'Convex_hull_3', 'HalfedgeDS', 'Interpolation', 'Kernel', 'Mesh_2',
    'Mesh_3', 'Point_set_3', 'Point_set_processing_3',
    'Polygon_mesh_processing', 'Polyhedron_3', 'Polyline_simplification_2',
    'Shape_detection', 'Spatial_searching', 'Surface_mesher',
    'Triangulation_2', 'Triangulation_3', 'Voronoi_diagram_2'
]

CONAN_PROFILE = 'skbuild_conan_py'  # the default profile of skbuild-conan


def get_cgal_version():
    """Return the version of CGAL that Conan resolves from conanfile.txt,
    which is the CGAL the bindings are then built with."""
    conan = [sys.executable, '-m', 'conans.conan']
    try:
        subprocess.run(conan + ['profile', 'detect', '--name', CONAN_PROFILE, '--exist-ok'],
                       capture_output=True, text=True, check=True)
        result = subprocess.run(
            conan + ['graph', 'info', 'conanfile.txt', '--profile:all', CONAN_PROFILE,
                     '--format=json'],
            capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        sys.exit(f"Could not resolve the CGAL version with Conan:\n{e.stderr}")
    nodes = json.loads(result.stdout)['graph']['nodes'].values()
    return next(node['version'] for node in nodes if node.get('name') == 'cgal')


def get_sdist_version():
    """Return the version recorded in PKG-INFO, which exists only when building
    from a source distribution, or None. The version of a package built from
    an sdist must stay the version the sdist was created with."""
    pkg_info = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'PKG-INFO')
    if not os.path.exists(pkg_info):
        return None
    with open(pkg_info, encoding='utf-8') as f:
        for line in f:
            if line.startswith('Version:'):
                return line.split(':', 1)[1].strip()
    return None


def prepend_flags(variable, flags):
    """Prepend flags to an environment variable, keeping the flags it already
    has (for example from CI), which then come last and take precedence."""
    os.environ[variable] = ' '.join(filter(None, [flags, os.environ.get(variable)]))


os.environ['CMAKE_POLICY_VERSION_MINIMUM'] = '3.10'
prepend_flags('CFLAGS', '-std=gnu17')
prepend_flags('CXXFLAGS', '-std=gnu++17')

setup(
    name='cgal',
    version=(os.environ.get('CGAL_PYTHON_MODULE_VERSION')
             or get_sdist_version()
             or get_cgal_version()),
    author="CGAL Project",
    description="CGAL bindings for Python.",
    long_description="""
        The CGAL Bindings project allows the use of some packages of CGAL, the
        Computational Geometry Algorithms Library, with Python. This project is
        experimental, and more packages will be added over time.
        For more information, visit https://github.com/CGAL/cgal-swig-bindings/wiki.
    """,
    long_description_content_type="text/markdown",
    url="https://github.com/CGAL/cgal-swig-bindings",
    # With CGAL_PYTHON_MODULE_VERSION set, CGAL is provided from outside Conan;
    # otherwise CGAL and its dependencies come from conanfile.txt.
    **({'conan_requirements': ["cmake/[>=3.12 <4]", "gmp/[>=6.3]", "mpfr/[>=4.2]"]}
       if os.environ.get('CGAL_PYTHON_MODULE_VERSION')
       else {'conanfile': 'conanfile.txt'}),
    packages=['CGAL'] + [f'CGAL.CGAL_{m}' for m in CGAL_MODULES],
    package_dir=(
        {'CGAL': 'SWIG_CGAL/files'} |
        {f'CGAL.CGAL_{m}': f'SWIG_CGAL/{m}' for m in CGAL_MODULES}
    ),
    include_package_data=True,
    python_requires='>=3.9',
    cmake_args=[
        '-DBUILD_JAVA=OFF',
        '-DBUILD_PYTHON=ON',
        '-DINSTALL_FROM_SETUP=ON',
        '-DCMAKE_BUILD_TYPE=Release',
        f'-DPython_EXECUTABLE={sys.executable}'
    ],
)
