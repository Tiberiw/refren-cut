import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Card } from "./Card";
import { ColorField } from "./ColorField";
import { CtaButton } from "./CtaButton";
import { DropZone } from "./DropZone";
import { Header } from "./Header";
import { Pill } from "./Pill";
import { Slider } from "./Slider";
import { Toggle } from "./Toggle";

describe("Toggle", () => {
  it("thumb is yellow when on and grey when off; track stays void", () => {
    const { rerender } = render(<Toggle on={false} onChange={() => {}} label="Snap" />);
    const thumb = screen.getByTestId("toggle-thumb");
    expect(thumb.className).not.toContain("bg-yellow");
    expect(thumb.className).toContain("bg-thumb-off");
    rerender(<Toggle on onChange={() => {}} label="Snap" />);
    expect(screen.getByTestId("toggle-thumb").className).toContain("bg-yellow");
    expect(screen.getByRole("switch").className).toContain("bg-void");
  });

  it("calls onChange with the flipped value", () => {
    const onChange = vi.fn();
    render(<Toggle on={false} onChange={onChange} label="Snap" />);
    fireEvent.click(screen.getByRole("switch"));
    expect(onChange).toHaveBeenCalledWith(true);
  });
});

describe("Pill", () => {
  it("inactive is control + muted; active is surface + purple border + primary text", () => {
    const { rerender } = render(<Pill active={false}>Hero</Pill>);
    let el = screen.getByRole("button", { name: "Hero" });
    expect(el.className).toContain("bg-control");
    expect(el.className).toContain("text-muted");
    rerender(<Pill active>Hero</Pill>);
    el = screen.getByRole("button", { name: "Hero" });
    expect(el.className).toContain("border-purple");
    expect(el.className).toContain("bg-surface");
    expect(el.className).toContain("text-primary");
    expect(el.className).not.toContain("yellow");
  });
});

describe("CtaButton", () => {
  it("uses the export gradient when enabled", () => {
    render(<CtaButton>Export</CtaButton>);
    expect(screen.getByRole("button", { name: "Export" }).className).toContain("bg-grad-export");
  });

  it("disabled has no gradient and does not fire", () => {
    const onClick = vi.fn();
    render(<CtaButton disabled onClick={onClick}>Generate</CtaButton>);
    const el = screen.getByRole("button", { name: "Generate" });
    expect(el.className).not.toContain("bg-grad-export");
    expect(el.className).toContain("bg-control");
    fireEvent.click(el);
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe("Slider", () => {
  it("shows the yellow value badge only while dragging", () => {
    render(<Slider label="Speed" value={1.5} min={0.5} max={2} step={0.1} onChange={() => {}}
                   format={(v) => `${v}×`} />);
    expect(screen.queryByText("1.5×")).toBeNull();
    fireEvent.pointerDown(screen.getByRole("slider"));
    const badge = screen.getByText("1.5×");
    expect(badge.className).toContain("bg-yellow");
    fireEvent.pointerUp(screen.getByRole("slider"));
    expect(screen.queryByText("1.5×")).toBeNull();
  });

  it("fills blue up to the value", () => {
    render(<Slider label="Speed" value={1.25} min={0.5} max={2} step={0.05} onChange={() => {}} />);
    expect(screen.getByTestId("slider-fill").style.width).toBe("50%");
    expect(screen.getByTestId("slider-fill").className).toContain("bg-blue");
  });

  it("reports changes as numbers", () => {
    const onChange = vi.fn();
    render(<Slider label="Length" value={30} min={20} max={40} step={1} onChange={onChange} />);
    fireEvent.change(screen.getByRole("slider"), { target: { value: "35" } });
    expect(onChange).toHaveBeenCalledWith(35);
  });
});

describe("DropZone", () => {
  it("passes dropped files to onFiles and highlights on drag-over", () => {
    const onFiles = vi.fn();
    render(<DropZone accept=".mp4,.mov" multiple onFiles={onFiles} label="Drop footage" />);
    const zone = screen.getByTestId("dropzone");
    fireEvent.dragOver(zone, { dataTransfer: { files: [] } });
    expect(zone.className).toContain("border-purple");
    const file = new File(["x"], "a.mp4", { type: "video/mp4" });
    fireEvent.drop(zone, { dataTransfer: { files: [file] } });
    expect(onFiles).toHaveBeenCalledWith([file]);
    expect(zone.className).not.toContain("border-purple");
  });
});

describe("Card", () => {
  it("selected gets the 2px yellow frame, unselected the subtle hairline", () => {
    const { rerender } = render(<Card selected={false}>x</Card>);
    expect(screen.getByTestId("card").className).toContain("border-subtle");
    rerender(<Card selected>x</Card>);
    expect(screen.getByTestId("card").className).toContain("border-yellow");
  });
});

describe("Header", () => {
  it("renders left, center and right slots", () => {
    render(<Header left={<span>L</span>} center={<span>C</span>} right={<span>R</span>} />);
    expect(screen.getByText("L")).toBeTruthy();
    expect(screen.getByText("C")).toBeTruthy();
    expect(screen.getByText("R")).toBeTruthy();
  });
});

describe("ColorField", () => {
  it("accepts a typed hex colour and ignores invalid text", () => {
    const onChange = vi.fn();
    render(<ColorField label="Highlight" value="#FFE500" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: /Highlight/ }));
    const input = screen.getByLabelText("Hex");
    fireEvent.change(input, { target: { value: "#39ff14" } });
    expect(onChange).toHaveBeenLastCalledWith("#39FF14");
    onChange.mockClear();
    fireEvent.change(input, { target: { value: "green" } });
    expect(onChange).not.toHaveBeenCalled();
  });
});
