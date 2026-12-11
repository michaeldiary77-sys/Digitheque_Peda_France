import { Outlet } from 'react-router-dom'

/** Écrans plein écran (passage d'un quiz) : pas de menu latéral. */
export function FocusLayout() {
  return (
    <div className="min-h-screen bg-paper">
      <Outlet />
    </div>
  )
}
