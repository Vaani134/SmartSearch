import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import toast from 'react-hot-toast'

const Navbar = () => {
  const { user, logout } = useAuth()
  const location = useLocation()

  const handleLogout = async () => {
    try {
      await logout()
      toast.success('Logged out successfully')
    } catch (error) {
      toast.error('Logout failed')
    }
  }

  const isActive = (path) => location.pathname === path

  if (!user) return null

  return (
    <nav className="bg-gray-800 border-b border-gray-700">
      <div className="container mx-auto px-4">
        <div className="flex items-center justify-between h-16">
          <div className="flex items-center space-x-8">
            <Link to="/" className="text-xl font-bold text-blue-500">
              Product Search
            </Link>
            <div className="flex space-x-4">
              <Link
                to="/"
                className={`px-3 py-2 rounded-md ${
                  isActive('/') ? 'bg-gray-700 text-white' : 'text-graymnbv c-300 hover:bg-gray-700'
                }`}
              >
                Dashboard
              </Link>
              <Link
                to="/search"
                className={`px-3 py-2 rounded-md ${
                  isActive('/search') ? 'bg-gray-700 text-white' : 'text-gray-300 hover:bg-gray-700'
                }`}
              >
                Search
              </Link>
              {user.role === 'admin' && (
                <Link
                  to="/users"
                  className={`px-3 py-2 rounded-md ${
                    isActive('/users') ? 'bg-gray-700 text-white' : 'text-gray-300 hover:bg-gray-700'
                  }`}
                >
                  Users
                </Link>
              )}
              <Link
                to="/audit"
                className={`px-3 py-2 rounded-md ${
                  isActive('/audit') ? 'bg-gray-700 text-white' : 'text-gray-300 hover:bg-gray-700'
                }`}
              >
                Audit Logs
              </Link>
              {user.role === 'admin' && (
                <Link
                  to="/mba"
                  className={`px-3 py-2 rounded-md ${
                    isActive('/mba') ? 'bg-gray-700 text-white' : 'text-gray-300 hover:bg-gray-700'
                  }`}
                >
                  MBA
                </Link>
              )}
            </div>
          </div>
          <div className="flex items-center space-x-4">
            <span className="text-sm text-gray-300">{user.email}</span>
            <span className={`px-2 py-1 text-xs rounded ${
              user.role === 'admin' ? 'bg-purple-600' : 'bg-blue-600'
            }`}>
              {user.role}
            </span>
            <Link to="/profile" className="text-gray-300 hover:text-white">
              Profile
            </Link>
            <Link to="/passkeys" className="text-gray-300 hover:text-white">
              Passkeys
            </Link>
            <button onClick={handleLogout} className="btn-secondary">
              Logout
            </button>
          </div>
        </div>
      </div>
    </nav>
  )
}

export default Navbar
