import { useAuth } from '../context/AuthContext'

const Dashboard = () => {
  const { user } = useAuth()

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Dashboard</h1>
      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="card">
          <h3 className="text-lg font-semibold mb-2">Welcome Back</h3>
          <p className="text-gray-400">{user?.full_name}</p>
          <p className="text-sm text-gray-500 mt-2">{user?.email}</p>
        </div>
        
        <div className="card">
          <h3 className="text-lg font-semibold mb-2">Role</h3>
          <span className={`inline-block px-3 py-1 rounded ${
            user?.role === 'admin' ? 'bg-purple-600' : 'bg-blue-600'
          }`}>
            {user?.role}
          </span>
        </div>
        
        <div className="card">
          <h3 className="text-lg font-semibold mb-2">Last Login</h3>
          <p className="text-gray-400">
            {user?.last_login ? new Date(user.last_login).toLocaleString() : 'First login'}
          </p>
        </div>
      </div>

      <div className="card">
        <h2 className="text-xl font-bold mb-4">Quick Actions</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <a href="/search" className="p-4 bg-gray-700 rounded-lg hover:bg-gray-600 transition">
            <h3 className="font-semibold mb-2">🔍 Search Products</h3>
            <p className="text-sm text-gray-400">Find products using hybrid search</p>
          </a>
          <a href="/passkeys" className="p-4 bg-gray-700 rounded-lg hover:bg-gray-600 transition">
            <h3 className="font-semibold mb-2">🔑 Manage Passkeys</h3>
            <p className="text-sm text-gray-400">Add or remove authentication devices</p>
          </a>
          {user?.role === 'admin' && (
            <>
              <a href="/users" className="p-4 bg-gray-700 rounded-lg hover:bg-gray-600 transition">
                <h3 className="font-semibold mb-2">👥 Manage Users</h3>
                <p className="text-sm text-gray-400">Create, edit, or delete users</p>
              </a>
              <a href="/audit" className="p-4 bg-gray-700 rounded-lg hover:bg-gray-600 transition">
                <h3 className="font-semibold mb-2">📋 View Audit Logs</h3>
                <p className="text-sm text-gray-400">Monitor system activity</p>
              </a>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

export default Dashboard
