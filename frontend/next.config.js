/** @type {import('next').NextConfig} */
const nextConfig = {
  // Sin redirecciones, las páginas estarán en sus rutas naturales
  distDir: process.env.NEXT_DIST_DIR || '.next',
  typescript: {
    tsconfigPath: 'tsconfig.build.json',
  },
}

module.exports = nextConfig
