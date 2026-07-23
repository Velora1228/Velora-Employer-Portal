"use client";

/* Shell-level error boundary — the BOUNDARY we agreed the shell owns from day
   one. The presentation is deliberately minimal (Slice 0); richer per-module
   error UX is extracted from Companies later. It catches render-time errors so
   a single broken surface never blanks the whole console. */

import { Component, type ReactNode } from "react";
import s from "./ErrorBoundary.module.css";

interface Props {
  children: ReactNode;
}
interface State {
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  reset = () => this.setState({ error: null });

  render() {
    if (this.state.error) {
      return (
        <div className={s.wrap} role="alert">
          <div className={s.card}>
            <h2 className={s.title}>Something went wrong on this screen</h2>
            <p className={s.body}>{this.state.error.message}</p>
            <button className={s.btn} onClick={this.reset}>
              Try again
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
