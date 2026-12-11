import '@testing-library/jest-dom/vitest'

// jsdom n'implémente pas scrollIntoView.
Element.prototype.scrollIntoView = () => {}
