import { useAuth } from '../context/AuthContext'

const Profile = () => {
  const { user } = useAuth()

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Profile</h1>

      <div className="card">
        <h2 className="text-xl font-semibold mb-4">Account Information</h2>
        <div className="space-y-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">Full Name</label>
            <p className="text-lg">{user?.full_name}</p>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Email</label>
            <p className="text-lg">{user?.email}</p>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Role</label>
            <span className={`inline-block px-3 py-1 rounded ${
              user?.role === 'admin' ? 'bg-purple-600' : 'bg-blue-600'
            }`}>
              {user?.role}
            </span>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Account Status</label>
            <span className={`inline-block px-3 py-1 rounded ${
              user?.is_active ? 'bg-green-600' : 'bg-red-600'
            }`}>
              {user?.is_active ? 'Active' : 'Inactive'}
            </span>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Member Since</label>
            <p className="text-lg">
              {user?.created_at ? new Date(user.created_at).toLocaleDateString() : 'N/A'}
            </p>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">Last Login</label>
            <p className="text-lg">
              {user?.last_login ? new Date(user.last_login).toLocaleString() : 'First login'}
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}

export default Profile
