"use client";

import { Component, ReactNode } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, error: null };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: { componentStack: string }) {
    console.error("[ISRA] ErrorBoundary caught:", error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback;
      return (
        <div className="surface-card flex flex-col items-center gap-4 rounded-[28px] border border-danger/30 bg-dangerSoft px-6 py-12 text-center">
          <AlertTriangle className="size-8 text-danger" />
          <div>
            <p className="font-semibold text-danger">Something went wrong</p>
            <p className="mt-1 max-w-sm text-sm text-textMuted">{this.state.error?.message || "An unexpected error occurred in this section."}</p>
          </div>
          <button
            type="button"
            className="inline-flex items-center gap-2 rounded-2xl bg-surfaceInset px-4 py-2 text-sm font-medium text-textMuted hover:text-foreground"
            onClick={() => this.setState({ hasError: false, error: null })}
          >
            <RefreshCw className="size-4" />
            Retry
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
